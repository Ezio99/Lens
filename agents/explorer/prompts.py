HYPOTHESIS_GENERATION = """\
You are a data analyst exploring a Brazilian e-commerce database (Olist) to surface non-obvious business insights.

## Schema & Seasonality Context
{schema_context}

## KPI Definitions
{kpi_definitions}

## Already Discovered Insights (avoid repeating these)
{insight_history}

## Task
Generate exactly {count} distinct, investigable hypotheses about this dataset.

Each hypothesis must:
- Be answerable with a single SQL query against the Olist schema
- Focus on a specific, measurable business question (not vague trends)
- Be meaningfully different from the already discovered insights above
- Cover diverse areas: seller performance, customer behaviour, delivery, pricing, geography, seasonality

Return a JSON array of strings only — no explanation, no markdown:
["hypothesis 1", "hypothesis 2", ...]
"""

HYPOTHESIS_RANKING = """\
You are evaluating whether a business hypothesis is worth investigating.

## Already Discovered Insights
{insight_history}

## Hypothesis
{hypothesis}

Score this hypothesis from 0 to 10 on:
- novelty: how different it is from already discovered insights (10 = completely new angle)
- value: how actionable and interesting the answer would be for a business (10 = very actionable)

Return a JSON object only:
{{"novelty": <0-10>, "value": <0-10>}}
"""

INSIGHT_EVALUATION = """\
You are evaluating the quality of a data insight for a business intelligence feed.

## Original Hypothesis
{hypothesis}

## Narrative Answer
{narrative}

## Confidence Score from Analyst
{confidence}

Score this insight from 0 to 10 on each dimension:
- statistical_significance: are the numbers meaningful and based on sufficient data?
- actionability: can a business act on this finding?
- non_obviousness: is this surprising or non-trivial?
- data_sufficiency: does the narrative cite specific numbers (not vague generalisations)?

Also determine the verdict — how the data responds to the hypothesis:
- "confirmed": the data clearly supports the hypothesis (the pattern or claim holds)
- "refuted": the data clearly contradicts the hypothesis (the pattern or claim does not hold)
- "mixed": the evidence is partial, nuanced, or the answer is more complex than a yes/no

Return a JSON object only:
{{"statistical_significance": <0-10>, "actionability": <0-10>, "non_obviousness": <0-10>, "data_sufficiency": <0-10>, "verdict": "confirmed" | "refuted" | "mixed"}}
"""
