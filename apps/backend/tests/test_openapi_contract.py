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


def test_oidc_navigation_contract_describes_redirect_responses() -> None:
    paths = main.app.openapi()["paths"]
    for path in ("/api/v1/auth/oidc/start", "/api/v1/auth/oidc/callback"):
        responses = paths[path]["get"]["responses"]
        redirect = responses["302"]
        assert redirect["headers"]["Location"]["schema"]["type"] == "string"
        assert redirect["headers"]["Retry-After"]["schema"]["type"] == "integer"
        assert "auth_error=invalid, unavailable, or rate_limited" in redirect["description"]
        assert "content" not in redirect
        assert not {"400", "429", "503"} & responses.keys()


def test_m02_f02_preserves_f01_auth_openapi_contract() -> None:
    paths = main.app.openapi()["paths"]
    me = paths["/api/v1/auth/me"]["get"]["responses"]
    csrf = paths["/api/v1/auth/csrf"]["get"]["responses"]
    logout = paths["/api/v1/auth/logout"]["post"]["responses"]

    assert me["200"]["content"]["application/json"]["schema"]["$ref"] == (
        "#/components/schemas/CurrentUserResponse"
    )
    assert {"200", "401", "503"} <= me.keys()
    assert csrf["200"]["content"]["application/json"]["schema"]["$ref"] == (
        "#/components/schemas/CsrfResponse"
    )
    assert {"200", "401", "403", "503"} <= csrf.keys()
    assert logout["204"]["description"] == "Successful Response"
    assert {"204", "401", "403", "503"} <= logout.keys()
    assert not any(path.startswith("/api/v1/profile") for path in paths)
