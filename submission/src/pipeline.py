
# =====================================================
# PROJECT: Egyptian Food Price Monitor
# STAGE 11: PIPELINE AUTOMATION AND LOGGING
# =====================================================

import argparse
import logging
import subprocess
import sys
import time

from pathlib import Path
from datetime import datetime, timezone

import yaml


# =====================================================
# 1. LOAD CONFIGURATION
# =====================================================

BASE_DIR = Path(__file__).resolve().parent.parent

SRC_DIR = BASE_DIR / "src"

with open(BASE_DIR / "config.yaml", encoding="utf-8") as file:
    config = yaml.safe_load(file)

LOGS_DIR = BASE_DIR / config["paths"]["logs"]

FINAL_DIR = BASE_DIR / config["paths"]["final"]

REPORTS_DIR = BASE_DIR / config["paths"]["reports"]

LOGS_DIR.mkdir(parents=True, exist_ok=True)


# =====================================================
# 2. CONFIGURE LOGGING
# =====================================================

def setup_logging():

    timestamp = datetime.now(timezone.utc).strftime(
        "%Y%m%d_%H%M%S_%f"
    )

    log_path = LOGS_DIR / f"pipeline_{timestamp}_UTC.log"

    logger = logging.getLogger("food_price_pipeline")

    logger.setLevel(logging.INFO)

    logger.propagate = False

    for handler in logger.handlers[:]:
        handler.close()
        logger.removeHandler(handler)

    formatter = logging.Formatter(

        "%(asctime)s UTC | %(levelname)s | %(message)s",

        datefmt="%Y-%m-%d %H:%M:%S"

    )

    formatter.converter = time.gmtime

    # Save logs to file

    file_handler = logging.FileHandler(

        log_path,

        encoding="utf-8"

    )

    file_handler.setFormatter(formatter)

    # Stable path required by the submission skeleton; retain timestamped history.
    latest_handler = logging.FileHandler(
        LOGS_DIR / "pipeline.log", mode="w", encoding="utf-8"
    )
    latest_handler.setFormatter(formatter)

    # Display logs in terminal

    console_handler = logging.StreamHandler(sys.stdout)

    console_handler.setFormatter(formatter)

    logger.addHandler(file_handler)

    logger.addHandler(latest_handler)

    logger.addHandler(console_handler)

    return logger, log_path


# =====================================================
# 3. DEFINE PIPELINE STAGES
# =====================================================

STAGES = [

    ("Source Discovery", "asmaa/discovery.py"),

    ("Data Ingestion", "ingestion.py"),

    ("Data Profiling", "asmaa/profiling.py"),

    ("Data Cleaning", "mariam/cleaning.py"),

    ("Text Processing", "youssef/text_processing.py"),

    ("Data Transformation", "doha/transformation.py"),

    ("Data Integration", "moaz/integration.py"),

    ("Data Validation", "abdelrahman/validation.py"),

    ("Data Visualization", "doha/visualization.py"),

    ("Data Publishing", "abdelrahman/publishing.py")

]


# =====================================================
# 4. RUN INDIVIDUAL STAGE
# =====================================================

def run_stage(
    stage_name,
    script_name,
    offline,
    logger
):

    script_path = SRC_DIR / script_name

    if not script_path.is_file():

        raise FileNotFoundError(

            f"Missing pipeline script: {script_path}"

        )

    command = [

        sys.executable,

        "-u",

        "-X",

        "utf8",

        str(script_path)

    ]

    # Offline option is used by the ingestion stage

    if script_name == "ingestion.py" and offline:

        command.append("--offline")

    logger.info("=" * 60)

    logger.info("STARTING: %s", stage_name)

    logger.info("Script: %s", script_name)

    start_time = time.perf_counter()

    process = subprocess.Popen(

        command,

        cwd=BASE_DIR,

        stdout=subprocess.PIPE,

        stderr=subprocess.STDOUT,

        text=True,

        encoding="utf-8",

        errors="replace",

        bufsize=1

    )

    # Display and save stage output

    for line in process.stdout:

        line = line.rstrip()

        if line:

            if "Warning:" in line:

                logger.warning(line)

            else:

                logger.info(line)

    process.stdout.close()

    return_code = process.wait()

    duration = round(

        time.perf_counter() - start_time,

        2

    )

    if return_code != 0:

        logger.error(

            "FAILED: %s | Return code: %s",

            stage_name,

            return_code

        )

        raise RuntimeError(

            f"Pipeline stopped at {stage_name}"

        )

    logger.info(

        "COMPLETED: %s | Duration: %.2f seconds",

        stage_name,

        duration

    )

    return {

        "stage": stage_name,

        "script": script_name,

        "status": "PASSED",

        "duration_seconds": duration

    }


# =====================================================
# 5. VERIFY FINAL DELIVERABLES
# =====================================================

def verify_outputs(logger):

    logger.info("Verifying final deliverables...")

    required_files = [

        BASE_DIR / "README.md",

        BASE_DIR / "schedule.md",

        LOGS_DIR / "pipeline.log",

        FINAL_DIR / "egypt_food_prices_monthly.csv",

        FINAL_DIR / "egypt_food_prices_pivot.csv",

        FINAL_DIR / "governorates_reference.csv",

        FINAL_DIR / "data_dictionary.csv",

        FINAL_DIR / "dataset_metadata.json",

        FINAL_DIR / "published_manifest.csv",

        REPORTS_DIR / "validation_report.md",

        REPORTS_DIR / "integration_report.md",

        REPORTS_DIR / "text_merge_audit.csv",

        REPORTS_DIR / "transformation_merge_audit.csv",

        REPORTS_DIR / "integration_merge_audit.csv",

        REPORTS_DIR / "validation_merge_audit.csv",

        REPORTS_DIR / "cleaning_changelog.csv",

        REPORTS_DIR / "data_quality_report.md",

        REPORTS_DIR / "series_name_breakdown.csv",

        REPORTS_DIR / "unit_conversion_table.csv",

        REPORTS_DIR / "visualization_report.md",

        REPORTS_DIR / "visualization_notes.md",

        REPORTS_DIR / "publishing_report.md"

    ]

    figures_dir = BASE_DIR / config["paths"]["figures"]

    required_figures = [

        "01_food_price_time_series.png",

        "02_unit_standardization_boxplots.png",

        "03_latest_month_yoy.png",

        "04_missingness_before_after.png",

        "05_price_distribution_before_after.png",

        "06_merge_match_results.png"

    ]

    required_files.extend(

        figures_dir / name

        for name in required_figures

    )

    missing = []

    for path in required_files:

        if path.is_file() and path.stat().st_size > 0:

            logger.info(

                "OUTPUT VERIFIED: %s",

                path.relative_to(BASE_DIR)

            )

        else:

            missing.append(str(path))

            logger.error("MISSING OUTPUT: %s", path)

    if missing:

        raise RuntimeError(

            f"Missing or empty deliverables: {missing}"

        )

    logger.info(

        "Verified deliverables: %s",

        len(required_files)

    )

    return len(required_files)


# =====================================================
# 6. CREATE PIPELINE SUMMARY
# =====================================================

def generate_summary(
    results,
    mode,
    duration,
    log_path,
    status,
    verified_outputs
):

    summary_path = (

        REPORTS_DIR / "pipeline_summary.md"

    )

    REPORTS_DIR.mkdir(

        parents=True,

        exist_ok=True

    )

    with open(
        summary_path,
        "w",
        encoding="utf-8"
    ) as file:

        file.write("# Pipeline Execution Summary\n\n")

        file.write(

            "Project: Egyptian Food Price Monitor\n\n"

        )

        file.write(

            f"- Execution mode: {mode}\n"

            f"- Execution time UTC: "

            f"{datetime.now(timezone.utc).isoformat()}\n"

            f"- Overall status: {status}\n"

            f"- Total duration: {duration:.2f} seconds\n"

            f"- Completed stages: {len(results)}\n"

            f"- Required stages: {len(STAGES)}\n"

            f"- Verified deliverables: {verified_outputs}\n"

            f"- Log file: {log_path.relative_to(BASE_DIR)}\n\n"

        )

        file.write("## Stage Execution Results\n\n")

        file.write(

            "| Stage | Script | Status | Duration (seconds) |\n"

            "|---|---|---|---:|\n"

        )

        for result in results:

            file.write(

                f"| {result['stage']} "

                f"| {result['script']} "

                f"| {result['status']} "

                f"| {result['duration_seconds']} |\n"

            )

        file.write("\n## Execution Policy\n\n")

        file.write(

            "- Stages execute sequentially.\n"

            "- The pipeline stops when a stage fails.\n"

            "- Offline mode uses saved raw snapshots.\n"

            "- Validation must pass before publishing.\n"

            "- Logs use UTC timestamps.\n"

            "- Raw source files are not modified by processing stages.\n"

        )

    return summary_path


# =====================================================
# 7. COMMAND LINE ARGUMENTS
# =====================================================

def parse_arguments():

    parser = argparse.ArgumentParser(

        description="Egyptian Food Price Monitor Pipeline"

    )

    parser.add_argument(

        "--offline",

        action="store_true",

        help="Use saved raw snapshots without network requests."

    )

    return parser.parse_args()


# =====================================================
# 8. MAIN PIPELINE
# =====================================================

def main():

    args = parse_arguments()

    logger, log_path = setup_logging()

    mode = "OFFLINE" if args.offline else "ONLINE"

    pipeline_start = time.perf_counter()

    results = []

    verified_outputs = 0

    status = "FAILED"

    logger.info("=" * 60)

    logger.info("EGYPTIAN FOOD PRICE MONITOR")

    logger.info("END-TO-END DATA WRANGLING PIPELINE")

    logger.info("Execution mode: %s", mode)

    logger.info("Total stages: %s", len(STAGES))

    logger.info("Log file: %s", log_path)

    logger.info("=" * 60)

    try:

        for stage_name, script_name in STAGES:

            result = run_stage(

                stage_name,

                script_name,

                args.offline,

                logger

            )

            results.append(result)

        verified_outputs = verify_outputs(logger)

        status = "SUCCESS"

    except Exception:

        logger.exception("PIPELINE EXECUTION FAILED")

    finally:

        duration = round(

            time.perf_counter() - pipeline_start,

            2

        )

        summary_path = generate_summary(

            results,

            mode,

            duration,

            log_path,

            status,

            verified_outputs

        )

        logger.info("=" * 60)

        logger.info("PIPELINE EXECUTION SUMMARY")

        logger.info("Execution mode: %s", mode)

        logger.info(

            "Completed stages: %s/%s",

            len(results),

            len(STAGES)

        )

        logger.info(

            "Total duration: %.2f seconds",

            duration

        )

        logger.info(

            "Verified deliverables: %s",

            verified_outputs

        )

        logger.info("Overall status: %s", status)

        logger.info("Summary report: %s", summary_path)

        logger.info("Log file: %s", log_path)

        if status == "SUCCESS":

            logger.info(

                "PIPELINE COMPLETED SUCCESSFULLY!"

            )

        else:

            logger.error(

                "PIPELINE FAILED. CHECK THE LOG FILE."

            )

        logger.info("=" * 60)

    return 0 if status == "SUCCESS" else 1


if __name__ == "__main__":

    sys.exit(main())
