"""Build the current product-grounded overview and purchase comparison."""
from pathlib import Path
import runpy

if __name__ == "__main__":
    runpy.run_path(str(Path(__file__).with_name("build_product_design.py")),run_name="__main__")
