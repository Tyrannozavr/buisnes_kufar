import pytest


@pytest.mark.asyncio
async def test_product_filters_include_catalog_price_bounds(async_client):
    response = await async_client.get("/api/v1/products/filters")
    assert response.status_code == 200
    body = response.json()
    assert "min_price" in body
    assert "max_price" in body
    if body["max_price"] is not None:
        assert body["max_price"] >= (body["min_price"] or 0)


@pytest.mark.asyncio
async def test_service_filters_include_catalog_price_bounds(async_client):
    response = await async_client.get("/api/v1/products/services/filters")
    assert response.status_code == 200
    body = response.json()
    assert "min_price" in body
    assert "max_price" in body
    if body["max_price"] is not None:
        assert body["max_price"] >= (body["min_price"] or 0)
