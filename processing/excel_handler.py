import pandas as pd


def excel_to_text(file_path: str) -> str:
    """Convert Excel to a readable markdown table for Claude."""
    df = pd.read_excel(file_path)
    return df.to_markdown(index=False)


def excel_to_json(file_path: str) -> list:
    """Convert Excel rows to a list of dicts for structured processing."""
    df = pd.read_excel(file_path)
    return df.to_dict(orient="records")


def write_column_to_excel(source_path: str, output_path: str, column_name: str, values: list) -> str:
    """
    Open an existing Excel file and append a new column with Claude's output.
    Preserves all original data.
    """
    df = pd.read_excel(source_path)
    df[column_name] = values
    df.to_excel(output_path, index=False)
    return output_path


def csv_to_text(file_path: str) -> str:
    """Convert CSV to a readable markdown table for Claude."""
    df = pd.read_csv(file_path)
    return df.to_markdown(index=False)


def write_column_to_csv(source_path: str, output_path: str, column_name: str, values: list) -> str:
    """
    Open an existing CSV file and append a new column with Claude's output.
    Preserves all original data.
    """
    df = pd.read_csv(source_path)
    df[column_name] = values
    df.to_csv(output_path, index=False)
    return output_path
