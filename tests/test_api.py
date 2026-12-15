# SPDX-FileCopyrightText: 2024 CERN.
# SPDX-License-Identifier: MIT
"""Test suite for the collections programmatic API."""

import pytest
from invenio_search.engine import dsl

from invenio_collections.api import Collection, CollectionTree


@pytest.fixture
def nested_collections(app, db):
    """Create a parent and a child collection."""
    tree = CollectionTree.create(
        title="Tree 1",
        order=10,
        slug="tree-1",
    )
    c1 = Collection.create(
        title="My Collection",
        search_query="metadata.title:hello",
        slug="my-collection",
        ctree=tree,
    )
    c2 = Collection.create(
        title="My Collection 2",
        search_query="metadata.creators.name:john",
        slug="my-collection-2",
        parent=c1,
    )
    return c1, c2


def test_create(app, db, community):
    """Test collection creation via API."""
    tree = CollectionTree.create(
        title="Tree 1",
        order=10,
        namespace_id=community.id,
        slug="tree-1",
    )

    collection = Collection.create(
        title="My Collection",
        search_query="*:*",
        slug="my-collection",
        ctree=tree,
    )

    read_c = Collection.read(id_=collection.id)
    assert read_c.id == collection.id
    assert read_c.title == "My Collection"
    assert read_c.collection_tree.id == tree.id

    # Use collection tree id
    collection = Collection.create(
        title="My Collection 2",
        search_query="*:*",
        slug="my-collection-2",
        ctree=tree.id,
    )

    read_c = Collection.read(id_=collection.id)
    assert read_c.id == collection.id
    assert collection.title == "My Collection 2"
    assert collection.collection_tree.id == tree.id


def test_resolve(app, db, community):
    """Test collection resolution."""
    tree = CollectionTree.create(
        title="Tree 1",
        order=10,
        namespace_id=community.id,
        slug="tree-1",
    )

    collection = Collection.create(
        title="My Collection",
        search_query="*:*",
        slug="my-collection",
        ctree=tree,
    )

    # Read by ID
    read_by_id = Collection.read(id_=collection.id)
    assert read_by_id.id == collection.id

    # Read by slug
    read_by_slug = Collection.read(slug="my-collection", ctree_id=tree.id)
    assert read_by_slug.id == read_by_id.id == collection.id


def test_query_build(nested_collections):
    """Test query building."""
    c1, c2 = nested_collections
    assert c2.query == c1.query & dsl.Q("query_string", query=c2.search_query)


def test_children(app, db):
    """Test children property."""
    tree = CollectionTree.create(
        title="Tree 1",
        order=10,
        slug="tree-1",
    )
    c1 = Collection.create(
        title="My Collection",
        search_query="*:*",
        slug="my-collection",
        ctree=tree,
    )
    c2 = Collection.create(
        title="My Collection 2",
        search_query="*:*",
        slug="my-collection-2",
        parent=c1,
    )
    c3 = Collection.create(
        title="My Collection 3",
        search_query="*:*",
        slug="my-collection-3",
        parent=c2,
    )
    assert c1.children == [c2]
    assert c2.children == [c3]
    assert c3.children == []


def test_query_extend(nested_collections):
    """Test extending a collection query."""
    _, c2 = nested_collections

    assert c2.extend_query("metadata.title:meeting") == (
        c2.query & dsl.Q("query_string", query="metadata.title:meeting")
    )


def test_query_custom_parser(nested_collections):
    """Test building and extending a collection query with a custom parser."""
    c1, c2 = nested_collections

    def parse(q):
        return dsl.Q("match", search=q)

    # custom parser provided, it is used for building the query
    assert c2.build_query(parse) == parse(c1.search_query) & parse(c2.search_query)

    # custom parser to the additional query as well.
    assert c2.extend_query("baz", parse) == c2.build_query(parse) & parse("baz")
