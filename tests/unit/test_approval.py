"""Unit tests for approval gate."""
import time
import pytest
from approval.approval_gate import ApprovalGate


class TestApprovalGate:
    def test_request_approval(self):
        gate = ApprovalGate(ttl=60)
        record = gate.request_approval("Should we proceed?", workflow_id="wf1")
        assert record["status"] == "pending"
        assert record["question"] == "Should we proceed?"
        assert record["id"]

    def test_approve(self):
        gate = ApprovalGate(ttl=60)
        record = gate.request_approval("Approve deployment?")
        result = gate.approve(record["id"], decided_by="admin")
        assert result["success"]
        assert result["approval"]["status"] == "approved"

    def test_deny(self):
        gate = ApprovalGate(ttl=60)
        record = gate.request_approval("Approve deployment?")
        result = gate.deny(record["id"], decided_by="admin", reason="Not ready")
        assert result["success"]
        assert result["approval"]["status"] == "denied"

    def test_double_approve_fails(self):
        gate = ApprovalGate(ttl=60)
        record = gate.request_approval("Test?")
        gate.approve(record["id"])
        result = gate.approve(record["id"])
        assert not result["success"]

    def test_expired(self):
        gate = ApprovalGate(ttl=0)  # 0 second TTL = instant expiry
        import time
        time.sleep(0.1)
        record = gate.request_approval("Test?")
        time.sleep(0.1)
        result = gate.approve(record["id"])
        assert not result["success"]
        assert "expired" in result["error"]

    def test_get_pending(self):
        gate = ApprovalGate(ttl=60)
        gate.request_approval("Q1")
        gate.request_approval("Q2")
        pending = gate.get_pending()
        assert len(pending) == 2

    def test_hooks(self):
        events = []
        gate = ApprovalGate(ttl=60)
        gate.add_hook(lambda e: events.append(e))
        record = gate.request_approval("Test?")
        gate.approve(record["id"])
        assert len(events) >= 2  # requested + approved
        assert events[0]["event_type"] == "approval:requested"
        assert events[-1]["event_type"] == "approval:approved"

    def test_history(self):
        gate = ApprovalGate(ttl=60)
        for i in range(3):
            r = gate.request_approval(f"Q{i}")
            gate.approve(r["id"])
        history = gate.get_history()
        assert len(history) == 3
