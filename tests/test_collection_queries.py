# SPDX-FileCopyrightText: 2026 CERN.
# SPDX-License-Identifier: MIT
"""Collection queries are parsed with the records service query parser."""

import uuid
from unittest.mock import MagicMock

import pytest
from flask_principal import AnonymousIdentity
from invenio_access.permissions import system_identity, system_permission
from invenio_records_resources.services.records.queryparser import (
    QueryParser,
    SearchFieldTransformer,
)
from invenio_records_resources.services.records.queryparser.transformer import (
    RestrictedTerm,
)
from invenio_search.engine import dsl

from invenio_collections.api import Collection, CollectionTree
from invenio_collections.services.service import CollectionsService


def qs(query):
    """Plain query string query."""
    return dsl.Q("query_string", query=query)


@pytest.fixture
def service(collections_service):
    """Collections service with search field aliases configured."""
    records_service = MagicMock()
    records_service.config.search.query_parser_cls = QueryParser.factory(
        mapping={
            "title": "metadata.title",
            "internal_notes.note": RestrictedTerm(system_permission),
        },
        tree_transformer_cls=SearchFieldTransformer,
    )

    return CollectionsService(
        collections_service.config,
        records_service,
    )


@pytest.fixture
def tree(db):
    """A collection tree in its own namespace."""
    return CollectionTree.create(
        title="Tree", slug=f"tree-{uuid.uuid4().hex[:8]}", namespace_id=uuid.uuid4()
    )


@pytest.fixture
def child(tree):
    """A collection whose parent uses an alias."""
    parent = Collection.create(
        slug="parent", title="P", search_query="title:query_1", ctree=tree
    )
    return parent.add(slug="child", title="C", search_query="title:query_2")


def searched_filter(service):
    """The `extra_filter` passed to the records service search."""
    return service.records_service.search.call_args.kwargs["extra_filter"]


def test_root_preview(app, service, tree):
    """Aliases are resolved in a root preview; full field names still work."""
    for search_query in ("title:test", "metadata.title:test"):
        service.preview_collection_records(
            system_identity,
            tree.slug,
            tree.namespace_id,
            data={"search_query": search_query},
        )
        assert searched_filter(service) == qs("metadata.title:test")


def test_nested_preview(app, service, tree, child):
    """Aliases are resolved in the ancestors' queries of a nested preview."""
    service.preview_collection_records(
        system_identity, tree.slug, tree.namespace_id, slug=child.slug
    )
    assert searched_filter(service) == qs("metadata.title:query_1") & qs(
        "metadata.title:query_2"
    )

    service.preview_collection_records(
        system_identity,
        tree.slug,
        tree.namespace_id,
        slug=child.slug,
        data={"search_query": "title:query_3"},
    )
    assert searched_filter(service) == (
        qs("metadata.title:query_1")
        & qs("metadata.title:query_2")
        & qs("metadata.title:query_3")
    )


def test_saved_collection(app, service, child):
    """Aliases are resolved in a saved collection and its ancestors' queries."""
    service.search_collection_records(system_identity, child)
    assert searched_filter(service) == qs("metadata.title:query_1") & qs(
        "metadata.title:query_2"
    )


def test_default_parser(app, service, tree, child):
    """Without aliases configured, the preview query is the same as before."""
    service.records_service.config.search.query_parser_cls = QueryParser
    service.preview_collection_records(
        system_identity, tree.slug, tree.namespace_id, slug=child.slug
    )
    assert searched_filter(service) == child.query


def test_root_preview_without_query(app, service, tree):
    """A preview without a query has no additional filter."""
    service.preview_collection_records(
        system_identity,
        tree.slug,
        tree.namespace_id,
    )

    assert searched_filter(service) is None
