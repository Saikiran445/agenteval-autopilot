"""Tool metadata used by the support agent UI and future Gemini tool binding."""

TOOLS = [
    {
        "name": "lookup_order",
        "description": "Look up order status by order ID.",
    },
    {
        "name": "lookup_refund_policy",
        "description": "Look up refund policy for a plan.",
    },
    {
        "name": "check_feature_entitlement",
        "description": "Check whether a customer has access to a feature.",
    },
    {
        "name": "create_support_ticket",
        "description": "Create a support ticket for human follow-up.",
    },
]

