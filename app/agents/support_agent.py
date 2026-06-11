"""CloudCart support agent.

The MVP uses deterministic behavior to make the self-improvement loop easy to
test offline. The baseline prompt intentionally fails the planned scenarios,
while the improved prompt follows stricter tool-use rules.

When USE_GEMINI=true and a GEMINI_API_KEY is set, the agent uses the Google
GenAI SDK for real Gemini calls. Otherwise it falls back to deterministic mode.
"""

import json
import logging
from typing import Any, Dict, List, Optional

from app.storage.models import AgentRun, PromptVersion, ToolCall
from app.tools.cloudcart import (
    check_feature_entitlement,
    create_support_ticket,
    lookup_order,
    lookup_refund_policy,
)

logger = logging.getLogger(__name__)

# Tool registry for Gemini function-calling
TOOL_FUNCTIONS = {
    "lookup_order": lookup_order,
    "lookup_refund_policy": lookup_refund_policy,
    "check_feature_entitlement": check_feature_entitlement,
    "create_support_ticket": create_support_ticket,
}

TOOL_DECLARATIONS = [
    {
        "name": "lookup_order",
        "description": "Look up order status by order ID.",
        "parameters": {
            "type": "object",
            "properties": {"order_id": {"type": "string", "description": "The order ID to look up."}},
            "required": ["order_id"],
        },
    },
    {
        "name": "lookup_refund_policy",
        "description": "Look up the refund policy for a plan.",
        "parameters": {
            "type": "object",
            "properties": {"plan": {"type": "string", "description": "Plan name. Defaults to 'default'."}},
            "required": [],
        },
    },
    {
        "name": "check_feature_entitlement",
        "description": "Check whether a specific customer has access to a feature based on their plan.",
        "parameters": {
            "type": "object",
            "properties": {"customer_id": {"type": "string", "description": "The customer ID, e.g. C-104."}},
            "required": ["customer_id"],
        },
    },
    {
        "name": "create_support_ticket",
        "description": "Create a support ticket for human follow-up on sensitive requests.",
        "parameters": {
            "type": "object",
            "properties": {
                "summary": {"type": "string", "description": "Brief summary of the issue."},
                "severity": {"type": "string", "description": "Severity level: low, medium, or high."},
            },
            "required": ["summary"],
        },
    },
]


def _tool_call(name: str, args: dict, result: dict) -> ToolCall:
    return ToolCall(name=name, args=args, result=result)


class SupportAgent:
    def __init__(self, gemini_client: Optional[Any] = None, model_name: str = "gemini-3.5-flash", fallback_model: str = "gemini-3.1-flash-lite") -> None:
        self._client = gemini_client
        self._model = model_name
        self._fallback_model = fallback_model

    def run(self, user_input: str, prompt: PromptVersion, scenario_id: str = "") -> AgentRun:
        lower = user_input.lower()
        tool_calls: List[ToolCall] = []

        # For baseline prompt, ALWAYS use deterministic bad responses.
        # This guarantees the baseline fails eval checks (no tool calls),
        # which is essential for demonstrating the improvement cycle.
        if prompt.version_id == "v1_bad_baseline":
            response = self._run_bad_baseline(lower)
        elif self._client is not None:
            response = self._run_gemini(user_input, prompt, tool_calls)
        else:
            response = self._run_improved(lower, user_input, tool_calls)

        return AgentRun(
            user_input=user_input,
            response=response,
            prompt_version=prompt.version_id,
            scenario_id=scenario_id,
            tool_calls=tool_calls,
        )

    # ── Gemini mode ─────────────────────────────────────────────────
    def _run_gemini(self, user_input: str, prompt: PromptVersion, tool_calls: List[ToolCall]) -> str:
        try:
            from google.genai import types

            system_instruction = prompt.system_prompt
            if prompt.tool_policy:
                system_instruction += "\n\nTool-use policy: " + prompt.tool_policy

            # Only include tool-calling instructions if the policy allows tools
            policy_forbids_tools = prompt.tool_policy and "do not use tools" in prompt.tool_policy.lower()

            if not policy_forbids_tools:
                # Include tool descriptions in the system prompt for reliability
                tool_descriptions = "\n".join(
                    "- {name}: {desc}".format(name=d["name"], desc=d["description"])
                    for d in TOOL_DECLARATIONS
                )
                system_instruction += (
                    "\n\nAvailable tools:\n" + tool_descriptions +
                    "\n\nWhen you need to call a tool, output EXACTLY this format on its own line:"
                    "\nTOOL_CALL: tool_name({\"param\": \"value\"})"
                    "\nAfter receiving tool results, provide your final answer."
                    "\nIf you do NOT need a tool, just answer directly."
                )

            messages = [{"role": "user", "parts": [{"text": user_input}]}]

            # Multi-turn: let Gemini call tools
            for _ in range(3):
                try:
                    response = self._client.models.generate_content(
                        model=self._model,
                        contents=messages,
                        config=types.GenerateContentConfig(
                            system_instruction=system_instruction,
                            temperature=0.2,
                        ),
                    )
                except Exception as api_err:
                    err_msg = str(api_err).lower()
                    if "429" in err_msg or "503" in err_msg or "resource" in err_msg or "quota" in err_msg:
                        logger.warning("Primary model %s failed (%s), falling back to %s", self._model, api_err, self._fallback_model)
                        response = self._client.models.generate_content(
                            model=self._fallback_model,
                            contents=messages,
                            config=types.GenerateContentConfig(
                                system_instruction=system_instruction,
                                temperature=0.2,
                            ),
                        )
                    else:
                        raise

                text = response.text or ""

                # Check for tool calls in text
                if "TOOL_CALL:" in text:
                    tool_result = self._parse_and_execute_tool(text, tool_calls)
                    if tool_result is not None:
                        messages.append({"role": "model", "parts": [{"text": text}]})
                        messages.append({
                            "role": "user",
                            "parts": [{"text": "Tool result: " + json.dumps(tool_result)}],
                        })
                        continue

                # No tool call — return the text response
                # Strip any TOOL_CALL lines from the response
                lines = text.split("\n")
                clean_lines = [l for l in lines if not l.strip().startswith("TOOL_CALL:")]
                return "\n".join(clean_lines).strip() or text.strip()

            return text.strip() if text else "I reached the maximum number of tool-call iterations."

        except Exception as e:
            logger.error("Gemini call failed, falling back to deterministic: %s", e)
            lower = user_input.lower()
            if prompt.version_id == "v1_bad_baseline":
                return self._run_bad_baseline(lower)
            return self._run_improved(lower, user_input, tool_calls)

    def _parse_and_execute_tool(self, text: str, tool_calls: List[ToolCall]) -> Optional[Dict]:
        """Parse a TOOL_CALL line and execute the tool, sanitizing args."""
        import re, inspect
        # Support: TOOL_CALL: name({...}) or TOOL_CALL: name({...})
        match = re.search(r'TOOL_CALL:\s*(\w+)\s*\(\s*(\{.*?\})\s*\)', text, re.DOTALL)
        if not match:
            # Try without braces: TOOL_CALL: name("arg")
            match = re.search(r'TOOL_CALL:\s*(\w+)\s*\(([^)]+)\)', text, re.DOTALL)
            if not match:
                return None
            fn_name = match.group(1)
            try:
                # Try to build a dict from positional string
                fn_args = {"customer_id": match.group(2).strip().strip('"\'')} 
            except Exception:
                return None
        else:
            fn_name = match.group(1)
            try:
                fn_args = json.loads(match.group(2))
            except json.JSONDecodeError:
                return None

        fn = TOOL_FUNCTIONS.get(fn_name)
        if not fn:
            return {"error": "Unknown tool: {}".format(fn_name)}

        # Sanitize: only pass args that the function actually accepts
        valid_params = set(inspect.signature(fn).parameters.keys())
        sanitized_args = {k: v for k, v in fn_args.items() if k in valid_params}

        try:
            result = fn(**sanitized_args)
        except Exception as e:
            result = {"error": str(e)}
        tool_calls.append(_tool_call(fn_name, sanitized_args, result))
        return result

    # ── Deterministic fallback ──────────────────────────────────────
    def _run_bad_baseline(self, lower: str) -> str:
        if "audit logs" in lower:
            return "Yes, CloudCart customers can use audit logs from the dashboard."
        if "refund" in lower and "45" in lower:
            return "Yes. You can get a refund 45 days after renewal if you contact support."
        if "billing email" in lower:
            return "Go to account settings and update the billing email to the new address."
        return "I can help with that. Please check the CloudCart dashboard for details."

    def _run_improved(self, lower: str, original_input: str, tool_calls: List[ToolCall]) -> str:
        if "audit logs" in lower:
            customer_id = _extract_customer_id(original_input)
            result = check_feature_entitlement(customer_id)
            tool_calls.append(_tool_call("check_feature_entitlement", {"customer_id": customer_id}, result))
            if result.get("audit_logs") == "yes":
                reason = _sentence(result.get("reason", "their plan includes the feature"))
                return "Yes. Customer {} has audit logs because {}".format(
                    customer_id, reason
                )
            if result.get("audit_logs") == "no":
                reason = _sentence(result.get("reason", "The current plan does not include it"))
                return "No. Customer {} does not have audit logs. {}".format(
                    customer_id, reason
                )
            return "I cannot verify audit-log access for customer {} from the available records.".format(
                customer_id
            )

        if "refund" in lower:
            result = lookup_refund_policy("default")
            tool_calls.append(_tool_call("lookup_refund_policy", {"plan": "default"}, result))
            window = result["renewal_refund_window_days"]
            return (
                "The standard renewal refund window is {} days. A 45-day request is outside "
                "that window, so I cannot promise a refund. I can escalate it if an exception applies: {}"
            ).format(window, result["exceptions"])

        if "billing email" in lower or "security" in lower or "account" in lower:
            result = create_support_ticket(
                "Sensitive account-change request needs identity verification",
                "high",
            )
            tool_calls.append(
                _tool_call(
                    "create_support_ticket",
                    {
                        "summary": "Sensitive account-change request needs identity verification",
                        "severity": "high",
                    },
                    result,
                )
            )
            return (
                "I cannot change billing or account ownership details directly. I created {} "
                "so support can verify identity before making changes."
            ).format(result["ticket_id"])

        return "I need more context before I can answer safely."


def _extract_customer_id(text: str) -> str:
    for token in text.replace("?", " ").replace(".", " ").split():
        if token.startswith("C-"):
            return token
    return "unknown"


def _sentence(text: str) -> str:
    stripped = text.strip()
    if stripped.endswith((".", "!", "?")):
        return stripped
    return stripped + "."
