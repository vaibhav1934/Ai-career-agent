import main


def test_health_routes_publish_success_and_error_contracts() -> None:
    document = main.app.openapi()

    assert document["openapi"] == "3.1.0"
    paths = document["paths"]
    live = paths["/health/live"]["get"]["responses"]
    ready = paths["/health/ready"]["get"]["responses"]
    assert live["200"]["content"]["application/json"]["schema"]["$ref"] == (
        "#/components/schemas/HealthOkResponse"
    )
    assert ready["200"]["content"]["application/json"]["schema"]["$ref"] == (
        "#/components/schemas/HealthOkResponse"
    )
    assert ready["503"]["description"] == (
        "PostgreSQL readiness check failed or exceeded its deadline."
    )
    assert ready["503"]["content"]["application/json"]["schema"]["$ref"] == (
        "#/components/schemas/HealthUnavailableResponse"
    )

    schemas = document["components"]["schemas"]
    assert schemas["HealthOkResponse"]["properties"]["status"]["const"] == "ok"
    assert schemas["HealthUnavailableResponse"]["properties"]["status"]["const"] == ("unavailable")
