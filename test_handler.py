import pytest
from handler import execute_action, handle_webhook

def test_calculate_kinship_probability_primary_action():
    payload = {
        "user_id": "123456789",
        "relative_ids": ["987654321", "456789123"]
    }
    tenant_ctx = {}
    result = execute_action("calculate_kinship_probability", payload, tenant_ctx)
    assert result["user_id"] == "123456789"
    assert result["status"] == "success"
    assert "kinship_probabilities" in result
    assert isinstance(result["kinship_probabilities"], list)
    assert len(result["kinship_probabilities"]) == 2

    # Check each relative_id is present and probability is in [0.2, 0.99]
    for rel in result["kinship_probabilities"]:
        assert rel["relative_id"] in payload["relative_ids"]
        assert 0.2 <= rel["probability"] <= 0.99
        assert isinstance(rel["probability"], float)

    # Check average_probability is correct
    probs = [rel["probability"] for rel in result["kinship_probabilities"]]
    avg = round(sum(probs) / len(probs), 4)
    assert result["average_probability"] == avg

def test_match_friend_similarity_and_process_cronocoins_transaction_edge_cases():
    # Edge case: high threshold, only one match
    payload = {
        "user_id": "123456789012",
        "relative_ids": ["987654321098", "456789123456", "111111111111"],
        "similarity_threshold": 0.95
    }
    tenant_ctx = {}
    result = execute_action("match_friend_similarity", payload, tenant_ctx)
    assert result["user_id"] == "123456789012"
    assert result["status"] == "success"
    assert result["threshold"] == 0.95
    assert isinstance(result["matches"], list)
    # All probabilities should be >= 0.2, so at least 0 or 1 matches for high threshold
    for m in result["matches"]:
        assert m["probability"] >= 0.95
    assert result["num_matches"] == len(result["matches"])

    # Edge case: process_cronocoins_transaction with large amount and overdue
    payload2 = {
        "user_id": "999999999999",
        "cronocoins_amount": 1_000_000,
        "transaction_type": "purchase",
        "overdue_days": 10,
        "user_cronocoins_balance": 15_000
    }
    result2 = execute_action("process_cronocoins_transaction", payload2, tenant_ctx)
    assert result2["user_id"] == "999999999999"
    assert result2["transaction"]["gross_amount"] == 1_000_000
    assert result2["transaction"]["fee"] == 20_000.0
    assert result2["transaction"]["tax"] == 1_000.0
    assert result2["transaction"]["net_amount"] == 979_000.0
    assert result2["vip_badge"] == "VIP Platinum"
    assert result2["overdue_days"] == 10
    assert result2["fine"] > 0
    assert result2["status"] == "success"
    # PIX BRCode must end with 4 hex digits (CRC)
    assert isinstance(result2["pix_brcode"], str)
    assert len(result2["pix_brcode"]) > 0
    assert result2["pix_brcode"][-4:].isalnum()

def test_handle_webhook_invoice_payment_failed():
    event_type = "invoice.payment_failed"
    payload = {
        "user_id": "123456789",
        "cronocoins_amount": 500,
        "overdue_days": 3
    }
    tenant_ctx = {}
    result = handle_webhook(event_type, payload, tenant_ctx)
    assert result["handled"] is True
    assert result["event_type"] == event_type
    assert result["action"] == "process_cronocoins_transaction"
    action_result = result["result"]
    assert action_result["user_id"] == "123456789"
    assert action_result["transaction"]["gross_amount"] == 500
    assert action_result["overdue_days"] == 3
    assert action_result["fine"] > 0
    assert action_result["status"] == "success"

def test_boundary_and_invalid_values():
    tenant_ctx = {}

    # Boundary: minimum valid user_id and amount
    payload = {
        "user_id": "123456",
        "relative_ids": ["654321"],
        "similarity_threshold": 0.2
    }
    result = execute_action("match_friend_similarity", payload, tenant_ctx)
    assert result["user_id"] == "123456"
    assert result["status"] == "success"
    assert isinstance(result["matches"], list)

    # Boundary: minimum valid cronocoins_amount
    payload2 = {
        "user_id": "123456",
        "cronocoins_amount": 1,
        "transaction_type": "refund"
    }
    result2 = execute_action("process_cronocoins_transaction", payload2, tenant_ctx)
    assert result2["transaction"]["gross_amount"] == 1
    assert result2["transaction"]["fee"] == 0.01
    assert result2["transaction"]["tax"] == 0.0
    assert result2["transaction"]["net_amount"] == 0.99
    assert result2["vip_badge"] == "Standard"

    # Invalid: user_id not numeric
    payload3 = {
        "user_id": "abc123",
        "relative_ids": ["987654321"]
    }
    with pytest.raises(ValueError):
        execute_action("calculate_kinship_probability", payload3, tenant_ctx)

    # Invalid: negative cronocoins_amount
    payload4 = {
        "user_id": "123456789",
        "cronocoins_amount": -100,
        "transaction_type": "purchase"
    }
    with pytest.raises(ValueError):
        execute_action("process_cronocoins_transaction", payload4, tenant_ctx)

    # Invalid: unknown action
    payload5 = {
        "user_id": "123456789"
    }
    result5 = execute_action("unknown_action", payload5, tenant_ctx)
    assert result5["status"] == "error"
    assert "Unknown action" in result5["error"]

    # handle_webhook: unknown event_type
    result6 = handle_webhook("unhandled.event", {}, tenant_ctx)
    assert result6["handled"] is False
    assert result6["status"] == "ignored"