def test_package_imports_when_installed() -> None:
    import app
    import evals

    assert app is not None and evals is not None
