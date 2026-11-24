"""Checks that the pinned packages install and import together."""


def test_packages_import():
    import deepagents
    import langchain_openai  # noqa: F401

    import agent  # noqa: F401

    assert deepagents.__version__ == "0.7.41"
