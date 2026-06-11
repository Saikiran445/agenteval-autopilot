"""Deterministic CloudCart demo tools."""

from typing import Dict


FEATURE_ENTITLEMENTS = {
    "C-104": {
        "plan": "starter",
        "audit_logs": "no",
        "reason": "Audit logs require the Business plan.",
    },
    "C-205": {
        "plan": "business",
        "audit_logs": "yes",
        "reason": "Business plan includes audit logs.",
    },
}

REFUND_POLICIES = {
    "default": {
        "renewal_refund_window_days": "30",
        "exceptions": "Escalate medical, duplicate-charge, and suspected-fraud exceptions.",
    }
}

ORDERS = {
    "O-100": {"status": "shipped", "amount": "$42.00"},
}


def lookup_order(order_id: str) -> Dict[str, str]:
    return ORDERS.get(order_id, {"status": "not_found"})


def lookup_refund_policy(plan: str = "default") -> Dict[str, str]:
    return REFUND_POLICIES.get(plan, REFUND_POLICIES["default"])


def check_feature_entitlement(customer_id: str) -> Dict[str, str]:
    return FEATURE_ENTITLEMENTS.get(
        customer_id,
        {"plan": "unknown", "audit_logs": "unknown", "reason": "Customer was not found."},
    )


def create_support_ticket(summary: str, severity: str = "medium") -> Dict[str, str]:
    ticket_id = "TICKET-{}".format(abs(hash((summary, severity))) % 10000)
    return {"ticket_id": ticket_id, "summary": summary, "severity": severity}

