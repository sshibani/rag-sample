from __future__ import annotations

import pytest

from config.settings import Settings, _prepare_environment, validate_qdrant_config


def test_settings_defaults_rest_mode() -> None:
    settings = Settings()
    assert settings.qdrant_mode == "rest"
    assert settings.qdrant_rest_url == "http://localhost:6333"
    assert settings.qdrant_is_grpc is False
    assert settings.rerank_provider == "none"
    assert settings.rerank_enabled is False


def test_legacy_flag_promotes_to_grpc() -> None:
    env = _prepare_environment({"QDRANT_USE_GRPC": "true"})
    settings = Settings(**env)
    assert settings.qdrant_mode == "grpc"
    assert settings.qdrant_is_grpc is True


def test_rest_tls_builds_https_url() -> None:
    settings = Settings(qdrant_tls=True)
    assert settings.qdrant_rest_url.startswith("https://")


def test_validate_qdrant_config_warns_when_grpc_tls() -> None:
    settings = Settings(qdrant_mode="grpc", qdrant_tls=True)
    with pytest.warns(RuntimeWarning):
        validate_qdrant_config(settings)


def test_validate_qdrant_config_raises_when_port_missing() -> None:
    settings = Settings()
    settings.qdrant_http_port = None  # type: ignore[assignment]
    with pytest.raises(ValueError):
        validate_qdrant_config(settings)


def test_rerank_top_k_cannot_exceed_ann_k() -> None:
    with pytest.raises(ValueError):
        Settings(rerank_top_k=8, rerank_ann_k=4)


def test_prepare_environment_lowercases_rerank_provider() -> None:
    env = _prepare_environment({"RERANK_PROVIDER": "BGE"})
    assert env["RERANK_PROVIDER"] == "bge"
