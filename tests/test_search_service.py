"""Tests for server/services/search_service.py."""

import pytest
from unittest.mock import AsyncMock, patch
from server.services.search_service import SearchService

@pytest.mark.asyncio
async def test_search_service_disabled():
    service = SearchService(api_key="", enabled=True)
    assert service.enabled is False
    results = await service.search("test")
    assert results == []

@pytest.mark.asyncio
async def test_search_service_enabled_but_no_key():
    service = SearchService(api_key=" ", enabled=True)
    assert service.enabled is False

@pytest.mark.asyncio
async def test_search_service_success():
    service = SearchService(api_key="test-key", enabled=True)
    mock_data = {
        "results": [
            {"title": "Result 1", "content": "Content 1", "url": "http://example.com/1"},
            {"title": "Result 2", "content": "Content 2", "url": "http://example.com/2"}
        ]
    }
    
    with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
        mock_response = AsyncMock()
        mock_response.status_code = 200
        # json() is a sync method in httpx.Response
        from unittest.mock import Mock
        mock_response.json = Mock(return_value=mock_data)
        mock_post.return_value = mock_response
        
        results = await service.search("iphone panic")
        assert len(results) == 2
        assert results[0]["title"] == "Result 1"

@pytest.mark.asyncio
async def test_get_search_context():
    service = SearchService(api_key="test-key", enabled=True)
    mock_data = {
        "results": [
            {"title": "Result 1", "content": "Content 1", "url": "http://example.com/1"}
        ]
    }
    
    with patch.object(service, "search", new_callable=AsyncMock) as mock_search:
        mock_search.return_value = mock_data["results"]
        
        context = await service.get_search_context("iphone panic")
        assert "--- Web Search Context ---" in context
        assert "Result 1" in context
        assert "Content 1" in context
        assert "http://example.com/1" in context
