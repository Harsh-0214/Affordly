from affordly.db import connection_options


def test_local_address_is_left_alone() -> None:
    address = "postgresql+asyncpg://user:secret@db:5432/affordly"
    url, options = connection_options(address)
    assert url.render_as_string(hide_password=False) == address
    assert options == {}


def test_hosted_address_is_made_to_fit_asyncpg() -> None:
    url, options = connection_options(
        "postgres://user:p%40ss@ep-a.neon.tech/main?sslmode=require&channel_binding=require"
    )
    assert url.drivername == "postgresql+asyncpg"
    assert url.password == "p@ss"
    assert not url.query
    assert options == {"ssl": "require"}


def test_pooled_address_does_not_reuse_prepared_statements() -> None:
    _, options = connection_options("postgresql://user:secret@ep-a-pooler.neon.tech/main")
    assert options["statement_cache_size"] == 0
    assert options["prepared_statement_cache_size"] == 0
    name = options["prepared_statement_name_func"]
    assert name() != name()
