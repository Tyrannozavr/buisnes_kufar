from types import SimpleNamespace

from app.api.permissions import deal_side
from app.core.security import access_token_claims, create_access_token, decode_token


def test_access_token_contains_company_and_role():
    user = SimpleNamespace(id=7, company_id=3, role="owner", email="a@b.c")
    payload = decode_token(create_access_token(access_token_claims(user)))
    assert payload["sub"] == "7"
    assert payload["company_id"] == 3
    assert payload["role"] == "owner"
    assert payload["email"] == "a@b.c"


def test_deal_side_from_company_id():
    assert deal_side(1, 2, 1) == "seller"
    assert deal_side(2, 2, 1) == "buyer"
    assert deal_side(9, 2, 1) is None
