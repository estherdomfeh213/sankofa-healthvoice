import json
from main import lambda_handler

def test_invalid_route_returns_404():
    event = {
        "httpMethod": "GET",
        "path": "/does-not-exist"
    }
    response = lambda_handler(event, None)
    assert response["statusCode"] == 404

def test_invalid_status_returns_400():
    event = {
        "httpMethod": "PUT",
        "path": "/admin/complaints/123",
        "body": json.dumps({"status": "BadStatus"})
    }
    response = lambda_handler(event, None)
    assert response["statusCode"] == 400