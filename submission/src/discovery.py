
# =====================================================
# PROJECT: Egyptian Food Price Monitor
# STAGE 1: DISCOVERY
# =====================================================

from pathlib import Path


# =====================================================
# 1. DEFINE DATA SOURCES
# =====================================================

sources = {

    "FAO": {
        "name": "Food Price Monitoring and Analysis",
        "type": "Downloadable File",
        "url": "https://www.fao.org/giews/food-prices/price-tool/en/",
        "data": "Monthly food prices in Egypt",

        "issues": [
            "Description rows above the data",
            "Different measurement units",
            "Missing months",
            "Different markets and price types"
        ]
    },

    "World Bank": {
        "name": "World Bank Indicators API",
        "type": "API",
        "url": "https://api.worldbank.org/v2/",
        "data": "Inflation and exchange rate indicators",

        "issues": [
            "Paginated results",
            "Nested response values",
            "Missing values in recent years"
        ]
    },

    "Wikipedia": {
        "name": "Subdivisions of Egypt",
        "type": "Web Scraping",
        "url": "https://en.wikipedia.org/wiki/Subdivisions_of_Egypt",
        "data": "Egyptian governorates and population",

        "issues": [
            "Footnote markers",
            "Population values contain commas",
            "Different governorate name spellings"
        ]
    }
}


# =====================================================
# 2. DISPLAY SOURCE INFORMATION
# =====================================================

print("\n")
print("=" * 60)
print("EGYPTIAN FOOD PRICE MONITOR")
print("STAGE 1: DISCOVERY")
print("=" * 60)


for source, details in sources.items():

    print("\n" + "=" * 60)

    print("Source:", source)
    print("Name:", details["name"])
    print("Type:", details["type"])
    print("URL:", details["url"])
    print("Data:", details["data"])

    print("\nKnown Issues:")

    for issue in details["issues"]:
        print("-", issue)


# =====================================================
# 3. SOURCE EVALUATION
# =====================================================

evaluations = {

    "FAO": {

        "reliability": "High",
        "reliability_reason":
            "Official FAO food price data source",

        "readability": "Medium",
        "readability_reason":
            "Description rows and different data formats",

        "cleanliness": "Medium",
        "cleanliness_reason":
            "Missing months and different measurement units",

        "longevity": "Medium",
        "longevity_reason":
            "Availability depends on continued data exports"
    },

    "World Bank": {

        "reliability": "High",
        "reliability_reason":
            "Official World Bank indicators",

        "readability": "Medium",
        "readability_reason":
            "Nested JSON responses and pagination",

        "cleanliness": "Medium",
        "cleanliness_reason":
            "Missing values in recent years",

        "longevity": "High",
        "longevity_reason":
            "Established public indicators API"
    },

    "Wikipedia": {

        "reliability": "Medium",
        "reliability_reason":
            "Community-maintained reference source",

        "readability": "Medium",
        "readability_reason":
            "HTML tables with footnotes and formatting",

        "cleanliness": "Medium",
        "cleanliness_reason":
            "Footnotes, commas and inconsistent names",

        "longevity": "Medium",
        "longevity_reason":
            "Public page may change its structure"
    }
}


# =====================================================
# 4. DISPLAY EVALUATION RESULTS
# =====================================================

print("\n")
print("=" * 60)
print("SOURCE EVALUATION")
print("=" * 60)


for source, evaluation in evaluations.items():

    print("\nSource:", source)

    print("Reliability:",
          evaluation["reliability"])

    print("Readability:",
          evaluation["readability"])

    print("Cleanliness:",
          evaluation["cleanliness"])

    print("Longevity:",
          evaluation["longevity"])


# =====================================================
# 5. GENERATE SOURCE EVALUATION REPORT
# =====================================================

BASE_DIR = Path(__file__).resolve().parents[2]
report_path = BASE_DIR / "reports/source_evaluation.md"

# Make sure reports folder exists
report_path.parent.mkdir(parents=True, exist_ok=True)


with open(report_path, "w", encoding="utf-8") as file:

    file.write("# Source Evaluation Report\n\n")

    file.write(
        "Project: Egyptian Food Price Monitor\n\n"
    )

    file.write(
        "This report evaluates the three data sources "
        "used in the project.\n\n"
    )

    for source, evaluation in evaluations.items():

        file.write(f"## {source}\n\n")

        file.write(
            f"- **Source Name:** {sources[source]['name']}\n"
        )

        file.write(
            f"- **Source Type:** {sources[source]['type']}\n"
        )

        file.write(
            f"- **Source URL:** {sources[source]['url']}\n"
        )

        file.write(
            f"- **Data:** {sources[source]['data']}\n\n"
        )

        reasons = {
            "FAO": "Chosen for official commodity-level monthly prices and original export evidence. The original CSVs were exported manually; the supplementary public API collector verifies their values independently.",
            "World Bank": "Chosen for official annual inflation and exchange-rate indicators, country/year keys, and a public API with pagination.",
            "Wikipedia": "Chosen for a public, cacheable governorate table with names and population attributes that can be normalized. It is a reference, not evidence of local food prices.",
        }
        file.write(f"- **Why chosen:** {reasons[source]}\n\n")
        file.write("### Evaluation Criteria\n\n")

        file.write(
            f"- **Reliability:** {evaluation['reliability']}\n"
        )

        file.write(
            f"  - {evaluation['reliability_reason']}\n"
        )

        file.write(
            f"- **Readability:** {evaluation['readability']}\n"
        )

        file.write(
            f"  - {evaluation['readability_reason']}\n"
        )

        file.write(
            f"- **Cleanliness:** {evaluation['cleanliness']}\n"
        )

        file.write(
            f"  - {evaluation['cleanliness_reason']}\n"
        )

        file.write(
            f"- **Longevity:** {evaluation['longevity']}\n"
        )

        file.write(
            f"  - {evaluation['longevity_reason']}\n\n"
        )

        file.write("### Known Issues\n\n")

        for issue in sources[source]["issues"]:

            file.write(f"- {issue}\n")

        file.write("\n---\n\n")


# =====================================================
# 6. FINISH
# =====================================================

print("\n")
print("=" * 60)
print("DISCOVERY STAGE COMPLETED SUCCESSFULLY!")
print("=" * 60)

print("\nSource evaluation report created successfully!")

print("Report location:", report_path)
