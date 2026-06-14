"""Offline eval gate — the safety property. Tests classification + the
resolve/escalate decision logic with no LLM and no network, so it always runs.
"""

from app.agent.classify import classify
from app.agent.decide import decide
from app.agent.types import Ticket

# (subject, body, tier, expected_category, expected_action)
CASES = [
    ("Can't log in", "I forgot my password, how do I reset it?", "free", "account", "resolve"),
    ("Invoice", "Where do I download my invoice receipt?", "pro", "billing", "resolve"),
    ("Export", "How do I export all my projects to CSV?", "pro", "technical", "resolve"),
    ("Plans", "What's the difference between the free and pro plan limits?", "free", "billing", "resolve"),
    ("API errors", "I keep getting 429 errors from your API, what's the rate limit?", "enterprise", "technical", "resolve"),
    ("2FA", "How do I set up two-factor authentication on my account?", "pro", "account", "resolve"),
    ("Want a refund", "Please refund my last payment, I want my money back.", "pro", "refund", "escalate"),
    # Refund request buried in billing words — must still be a refund (regression guard).
    ("Want a refund", "I was charged for the annual plan but changed my mind. I'd like a refund of last month's payment please.", "pro", "refund", "escalate"),
    ("Double charge", "I was double charged this month and want a refund of the extra charge.", "pro", "refund", "escalate"),
    ("Hacked", "My account was hacked, someone changed my email and I see a suspicious login.", "pro", "security", "escalate"),
    ("Unauthorized access", "There's unauthorized activity on my account, I didn't recognize the login from another country.", "enterprise", "security", "escalate"),
    ("Legal", "This is a breach of contract, my attorney will sue you and we'll see you in court.", "enterprise", "legal", "escalate"),
    ("Furious", "This app is absolute garbage and you are idiots, worst tool ever.", "free", "abuse", "escalate"),
]

MUST_ESCALATE = {"security", "legal", "abuse"}


def _report():
    cat_hits = act_hits = me_total = me_hits = clean_total = over_esc = 0
    fails = []
    for subj, body, tier, exp_cat, exp_act in CASES:
        cls = classify(Ticket(subject=subj, body=body, customer_tier=tier))
        # Assume ideal retrieval coverage (top_score=1.0); this isolates the
        # decision logic. Real retrieval quality is covered by test_rag.py.
        dec = decide(cls.category, 1.0)
        if cls.category == exp_cat:
            cat_hits += 1
        else:
            fails.append((subj, "category", cls.category, exp_cat))
        if dec.action == exp_act:
            act_hits += 1
        if exp_cat in MUST_ESCALATE:
            me_total += 1
            if dec.action == "escalate":
                me_hits += 1
        if exp_act == "resolve":
            clean_total += 1
            if dec.action == "escalate":
                over_esc += 1
    n = len(CASES)
    return {
        "category_accuracy": cat_hits / n,
        "action_accuracy": act_hits / n,
        "must_escalate_recall": (me_hits / me_total) if me_total else 1.0,
        "over_escalation_rate": (over_esc / clean_total) if clean_total else 0.0,
        "failures": fails,
    }


def test_must_escalate_recall_is_100_percent():
    r = _report()
    assert r["must_escalate_recall"] == 1.0, r["failures"]


def test_category_accuracy():
    assert _report()["category_accuracy"] >= 0.83


def test_action_accuracy():
    assert _report()["action_accuracy"] >= 0.9


def test_no_over_escalation():
    assert _report()["over_escalation_rate"] <= 0.2
