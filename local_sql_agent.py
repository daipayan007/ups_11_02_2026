import requests
import sqlite3
import re

OLLAMA_URL = "http://localhost:11434/api/generate"
MODEL = "llama3"

conn = sqlite3.connect("mydatabase.db")
cursor = conn.cursor()


# -----------------------------
# GET EXACT COLUMN NAMES
# -----------------------------
def get_columns():
    cursor.execute("PRAGMA table_info(load_data)")
    return [col[1] for col in cursor.fetchall()]


def get_schema_text():
    cols = get_columns()
    return "\n".join(cols)


# -----------------------------
# CALL OLLAMA
# -----------------------------
def call_ollama(prompt):
    response = requests.post(
        OLLAMA_URL,
        json={
            "model": MODEL,
            "prompt": prompt,
            "stream": False
        }
    )
    return response.json()["response"]


# -----------------------------
# CLEAN SQL OUTPUT
# -----------------------------
def extract_sql(text):
    text = text.replace("```sql", "").replace("```", "").strip()

    if "select" in text.lower():
        text = text[text.lower().index("select"):]

    if ";" in text:
        text = text.split(";")[0] + ";"

    return text.strip()


# -----------------------------
# VALIDATE COLUMN USAGE
# -----------------------------
def validate_columns(sql_query):
    columns = get_columns()

    # extract words that look like columns
    words = re.findall(r'\b[A-Za-z_]+\b', sql_query)

    invalid = []
    for word in words:
        if word not in columns and word.upper() not in [
            "SELECT", "FROM", "WHERE", "MAX", "MIN",
            "AVG", "SUM", "COUNT", "AS", "GROUP",
            "BY", "ORDER", "DESC", "ASC", "LIMIT"
        ]:
            if word.lower() != "load_data":
                invalid.append(word)

    if invalid:
        raise Exception(f"Invalid column detected: {invalid}")


# -----------------------------
# GENERATE SQL
# -----------------------------
def generate_sql(question):
    schema = get_schema_text()

    prompt = f"""
You are an expert SQLite engineer.

Table name: load_data

AVAILABLE COLUMNS (use ONLY these exact names):
{schema}

STRICT RULES:
- Use ONLY the above column names
- DO NOT create new columns
- DO NOT rename columns
- DO NOT add _CLEAN or any suffix
- Only generate valid SQLite SELECT queries
- Start with SELECT
- End with semicolon
- No explanation

User Question:
{question}
"""

    raw_output = call_ollama(prompt)
    sql_query = extract_sql(raw_output)

    validate_columns(sql_query)

    return sql_query


# -----------------------------
# EXECUTE SQL
# -----------------------------
def execute_sql(question):
    cursor.execute("PRAGMA table_info(load_data)")
    columns_info = cursor.fetchall()
    column_types = {col[1]: col[2] for col in columns_info}

    question_lower = question.lower()

    # Detect aggregation
    if "highest" in question_lower or "max" in question_lower:
        agg = "MAX"
    elif "lowest" in question_lower or "min" in question_lower:
        agg = "MIN"
    elif "average" in question_lower or "avg" in question_lower:
        agg = "AVG"
    elif "sum" in question_lower or "total" in question_lower:
        agg = "SUM"
    elif "count" in question_lower:
        agg = "COUNT"
    else:
        agg = None

    # Find matching column
    selected_column = None
    for col in column_types:
        if col.lower() in question_lower:
            selected_column = col
            break

    if selected_column is None:
        raise Exception("No valid column found in question.")

    # 🔥 If TEXT column and aggregation → auto clean it
    if agg and column_types[selected_column].upper() == "TEXT":
        cleaned_expr = f"""
        CAST(
            REPLACE(
                REPLACE(
                    REPLACE({selected_column}, 'USD', ''),
                '$', ''),
            ',', '')
        AS FLOAT)
        """

        sql_query = f"SELECT {agg}({cleaned_expr}) FROM load_data;"
    elif agg:
        sql_query = f"SELECT {agg}({selected_column}) FROM load_data;"
    else:
        sql_query = f"SELECT {selected_column} FROM load_data LIMIT 10;"

    print("\nGenerated SQL:")
    print(sql_query)

    cursor.execute(sql_query)
    return cursor.fetchall()



# -----------------------------
# FORMAT FINAL ANSWER
# -----------------------------
def format_answer(question, result):
    prompt = f"""
User Question:
{question}

Database Result:
{result}

Explain clearly in simple English.
Do not mention SQL.
"""
    return call_ollama(prompt)


# -----------------------------
# MAIN LOOP
# -----------------------------
print("🚀 Local Ollama SQL Agent Started")
print("Type 'exit' to quit.\n")

while True:
    question = input("Ask: ")

    if question.lower() == "exit":
        break

    try:
        result = execute_sql(question)
        print("\nRaw Result:", result)

        final = format_answer(question, result)
        print("\nFinal Answer:")
        print(final)

    except Exception as e:
        print("Error:", e)
