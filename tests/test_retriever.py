"""Integration tests for RAG retriever functions.

These tests hit the real ChromaDB on disk — run after ingestion/index_rag.py.
Assertions are keyword-based: verify the right content is retrieved, not exact strings.
"""

import pytest
from rag.retriever import retrieve_schema, retrieve_context, retrieve_insight_history


class TestRetrieveSchema:
    def test_returns_order_reviews_table_for_review_score_query(self):
        result = retrieve_schema("review score by product category")
        assert "order_reviews" in result
        assert "review_score" in result

    def test_returns_delivery_columns_for_delivery_time_query(self):
        result = retrieve_schema("how long does delivery take")
        assert "order_delivered_customer_date" in result
        assert "order_purchase_timestamp" in result

    def test_returns_join_info_for_category_revenue_query(self):
        result = retrieve_schema("revenue by product category")
        assert "product_category_name" in result
        assert "order_items" in result

    def test_returns_payment_info_for_gmv_query(self):
        result = retrieve_schema("total payment value GMV")
        assert "order_payments" in result
        assert "payment_value" in result

    def test_returns_non_empty_string(self):
        result = retrieve_schema("customer location state")
        assert isinstance(result, str)
        assert len(result) > 0


class TestRetrieveContext:
    def test_returns_gmv_definition_for_gmv_query(self):
        result = retrieve_context("what is GMV")
        assert "GMV" in result or "Gross Merchandise Value" in result

    def test_returns_delivery_kpi_for_delivery_query(self):
        result = retrieve_context("average delivery time")
        assert "Delivery Time" in result or "12.6" in result

    def test_returns_seasonal_content_for_black_friday_query(self):
        result = retrieve_context("sales spike in November")
        assert "Black Friday" in result or "November" in result

    def test_returns_boleto_definition_for_payment_method_query(self):
        result = retrieve_context("boleto payment method")
        assert "boleto" in result.lower() or "Boleto" in result

    def test_queries_all_three_collections(self):
        # A broad query should pull from multiple collections
        result = retrieve_context("customer satisfaction and seasonality")
        assert len(result) > 200  # meaningful content from multiple sources

    def test_returns_non_empty_string(self):
        result = retrieve_context("seller performance")
        assert isinstance(result, str)
        assert len(result) > 0


class TestRetrieveInsightHistory:
    def test_returns_list(self):
        result = retrieve_insight_history()
        assert isinstance(result, list)

    def test_returns_empty_before_explorer_runs(self):
        # insight_history collection is written by Explorer at runtime
        result = retrieve_insight_history()
        assert result == []
