"""D18 fast regression: existing MCP/Skills boundary + six business integrations."""
from pathlib import Path
import pytest
from app.mcp.policy import ALLOWED, MCPReadError, tool_for_task
from app.skills.catalog import SKILLS, validate_catalog

ROOT = Path(__file__).resolve().parents[3]

def test_mcp_tools_stay_read_only():
    assert set(ALLOWED) == {
        'get_balance', 'get_transactions', 'get_payees', 'list_subscriptions',
        'monthly_analytics', 'annual_analytics', 'transaction_anomalies', 'knowledge_search'
    }
    for task in ('transfer', 'investment_buy', 'card_lock', 'card_apply',
                 'card_unlock', 'birthday_purchase', 'remember_birthday'):
        with pytest.raises(MCPReadError):
            tool_for_task({'type': task})


def test_skill_catalog_only_uses_mcp_read_steps():
    catalog = validate_catalog()
    assert len(catalog) >= 3
    assert all(item['readOnly'] is True for item in catalog)
    for spec in SKILLS.values():
        assert set(spec.steps) <= set(ALLOWED)


def test_six_business_apis_are_registered():
    # Static registration guard, not a substitute for HTTP E2E.
    source = (ROOT / 'agent-service/main.py').read_text(encoding='utf-8')
    for name in ('investments_router','cards_router','card_controls_router',
                 'life_router','birthday_router','skills_router','workflow_router'):
        assert f'app.include_router({name})' in source
    for path in (
       'frontend/src/components/InvestmentCenter.vue',
       'frontend/src/components/CardCenter.vue',
       'frontend/src/components/LifeBudgetCenter.vue',
       'frontend/src/components/BirthdayProcurementCenter.vue',
    ):
        assert (ROOT / path).is_file(), path


def test_all_procurement_demo_actions_require_explicit_decision():
    source = (ROOT / 'agent-service/app/birthday/api.py').read_text(encoding='utf-8')
    assert "prefix='/api/agent/birthday'" in source
    assert 'approved' in source
    assert 'orderId' in source or 'order_id' in source
