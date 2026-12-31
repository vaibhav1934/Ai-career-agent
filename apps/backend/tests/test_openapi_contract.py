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
    assert "/api/v1/profile" in paths
    assert {"get", "put", "delete"} <= paths["/api/v1/profile"].keys()


def test_profile_contract_documents_private_endpoints() -> None:
    paths = main.app.openapi()["paths"]
    assert {"get", "post"} <= paths["/api/v1/profile/facts"].keys()
    assert {"get", "patch", "delete"} <= paths["/api/v1/profile/facts/{fact_id}"].keys()
    assert {"get", "post"} <= paths["/api/v1/profile/evidence"].keys()
    assert {"get", "patch", "delete"} <= paths["/api/v1/profile/evidence/{evidence_id}"].keys()
    assert {"put", "delete"} <= (
        paths["/api/v1/profile/facts/{fact_id}/evidence/{evidence_id}"].keys()
    )
    assert "201" in paths["/api/v1/profile"]["put"]["responses"]
    for path, methods in paths.items():
        if path.startswith("/api/v1/profile"):
            for operation in methods.values():
                assert {"401", "403", "404", "422", "500", "503"} <= operation["responses"].keys()


def test_match_contract_has_private_cookie_security() -> None:
    document = main.app.openapi()
    routes = {
        "/api/v1/job-matches": "post",
        "/api/v1/job-matches/{run_id}/jobs": "get",
        "/api/v1/job-matches/{run_id}/jobs/{job_id}": "get",
    }
    scheme = document["components"]["securitySchemes"]["SessionCookie"]
    assert scheme["type"] == "apiKey" and scheme["in"] == "cookie"
    for path, method in routes.items():
        operation = document["paths"][path][method]
        assert {"SessionCookie": []} in operation["security"]
        assert {"401", "403", "404", "422", "500", "503"} <= operation["responses"].keys()
    created = document["paths"]["/api/v1/job-matches"]["post"]["responses"]
    assert {"201", "409", "413", "429"} <= created.keys()
    retry = created["429"]["headers"]["Retry-After"]["schema"]
    assert retry["type"] == "integer" and retry["minimum"] == 1


def test_patch_fields_are_optional_without_misrepresenting_nullability() -> None:
    schemas = main.app.openapi()["components"]["schemas"]
    for model, nonnullable, nullable in (
        ("FactPatch", ("fact_type", "label", "confirmation_state"), ("detail",)),
        ("EvidencePatch", ("evidence_type", "title"), ("summary", "reference_url")),
    ):
        schema = schemas[model]
        assert not set(nonnullable) & set(schema.get("required", []))
        for field in nonnullable:
            prop = schema["properties"][field]
            assert prop.get("type") != "null"
            assert all(item.get("type") != "null" for item in prop.get("anyOf", []))
            assert "default" not in prop
        for field in nullable:
            assert any(item.get("type") == "null" for item in schema["properties"][field]["anyOf"])
