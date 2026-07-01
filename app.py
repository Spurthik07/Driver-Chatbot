from dotenv import load_dotenv
load_dotenv()
# ============================ Imports ============================
import os, threading, webbrowser, logging
from flask import Flask, request, jsonify, render_template
import google.generativeai as genai
import re
import sys
sys.stdout.reconfigure(encoding='utf-8')
from db_chat import get_db_connection  # ✅ Use shared DB connection from db_chat.py

# ============================ App Setup ============================
app = Flask(__name__)
logging.basicConfig(level=logging.INFO)

print("App started or restarted")

# ============================ Gemini Setup ============================
genai.configure(api_key=os.getenv("GEMINI_API_KEY"))
model = genai.GenerativeModel("gemini-1.5-flash")

# ============================ Auto-launch browser ============================
def open_browser():
    webbrowser.open("http://localhost:5000/chatbot-ui")

# ============================ Render UI ============================
@app.route("/chatbot-ui")
def ui():
    return render_template("chatbot_ui.html")

# ============================ Helper Functions ============================

# Generates a bar-like text visualization for numeric values (percentages)
def generate_text_bar(label, percent):
    try:
        value = float(percent.strip('%'))
        blocks = int(value / 2)
        bar = '█' * blocks
        return f"| {label:<25} {bar:<25} {value:.1f}% |"
    except Exception as e:
        logging.error(f"Error generating text bar")
        return f"| {label:<25} {'-'*10:<25} {percent} |"

# Extract driver ID from user input using pattern like ID001
def extract_driver_id(user_input):
    match = re.search(r"id0\d{2,}", user_input.lower())
    return match.group(0).upper() if match else None

# Find table and columns which contain driver data
def get_driver_table_and_columns(cur):
    try:
        cur.execute("SHOW TABLES")
        tables = [row[0] for row in cur.fetchall()]
        for table in tables:
            cur.execute(f"SHOW COLUMNS FROM {table}")
            columns = [col[0] for col in cur.fetchall()]
            col_lower = [c.lower() for c in columns]
            if any("driver" in c for c in columns) and any("name" in c for c in columns):
                id_col = next((col for col in columns if "id" in col.lower() and "driver" in col.lower()), None)
                return table, columns, id_col
#        logging.warning("No driver table found")
    except Exception as e:
        logging.error("Error fetching table and columns")
    return None, [], None

# Extract a valid column from user input
def extract_column(user_input, valid_columns):
    for col in valid_columns:
        if col in user_input:
            return col
    return None

# ============================ Sensitive Input Detection ============================
import re
from difflib import SequenceMatcher

sensitive_keywords = [
    "password", "passwd", "passwrd", "possward", "pasword", "p@ssword", "pa$$word","pwd",
    "credentials", "login", "secret", "confidential", "private", "security", "pin",
    "bank", "credit card", "access", "email", "login details","sensitive", "account", "cpassword"
]

# Normalize text by removing non-alphabet characters and lowercasing
def normalize(text):
    """Remove non-alphabet characters and lowercase"""
    return re.sub(r'[^a-z]', '', text.lower())

# Detect sensitive input using fuzzy matching and spaced versions
def is_sensitive_input(user_input):
    user_input_lower = user_input.lower()
    normalized_input = normalize(user_input)

    for keyword in sensitive_keywords:
        normalized_keyword = normalize(keyword)

        similarity = SequenceMatcher(None, normalized_keyword, normalized_input).ratio()
        if similarity > 0.55:
            return True

        # Detect spaced versions (e.g., p a s s w o r d)
        spaced_pattern = r"\b" + r"\s*".join(list(normalized_keyword)) + r"\b"
        if re.search(spaced_pattern, user_input_lower):
            return True

    return False

# ============================ Secure Column Helper ============================

# This function retrieves column names from a table, excluding sensitive columns
def get_safe_columns(cursor, table_name, db_name, excluded=["cpassword"]):
    """
    Returns a list of column names from the given table, excluding sensitive columns.
    """
    placeholders = ', '.join(['%s'] * len(excluded))
    query = f"""
        SELECT COLUMN_NAME
        FROM INFORMATION_SCHEMA.COLUMNS
        WHERE TABLE_NAME = %s
          AND TABLE_SCHEMA = %s
          AND COLUMN_NAME NOT IN ({placeholders})
    """
    cursor.execute(query, (table_name, db_name, *excluded))
    return [row[0] for row in cursor.fetchall()]


# ============================ Chat Endpoint ============================
@app.route("/chat", methods=["POST"])
def chat():
    user_input = request.json.get("message", "").strip().lower()
    logging.info(f"User input: {user_input}")

    #Security filters
    if is_sensitive_input(user_input):
        logging.warning("Blocked sensitive query attempt")
        return jsonify({"response": "❌ Access denied for security reasons."})

    if not user_input:
        return jsonify({"response": "⚠ Please enter a message."})

    # Additional sensitive keywords check
    secure = ["password", "login", "credentials", "secret", "confidential",' "private","sensitive", "access", "account", "email","login details", "security", "bank", "credit card", "pin"]]']
    if any(x in user_input for x in secure):
        logging.warning("User attempted to access secure information.")
        return jsonify({"response": "❌ Access denied for security reasons."})
     
    if "password" in user_input:
        return jsonify({"response": "❌ Access denied for security reasons."})

    unrelated = ["joke", "weather", "prime minister", "capital of", "song", "movie"]
    if any(x in user_input for x in unrelated):
        return jsonify({"response": " I can only answer truck driver-related queries."})

    if any(greet in user_input for greet in ["hi", "hello", "hey", "good morning", "good evening"]):
        return jsonify({"response": "👋 Hello! I'm your Driver Chatbot Assistant. How can I help you today?"})

    try:
        # ==================== DB Setup ====================
        conn = get_db_connection()
        cur = conn.cursor()
        
        # Extract relevant info
        driver_id = extract_driver_id(user_input)
        driver_table, valid_columns, id_column = get_driver_table_and_columns(cur)
        field = extract_column(user_input, valid_columns)
        
        # Block field access to password-like fields
        if field and "pass" in field.lower():
            logging.warning(f"Blocked direct field access attempt: {field}")
            return jsonify({"response": "❌ Access denied for security reasons."})

        # ==================== Specific Driver Details ====================
        if driver_id and driver_table:
            db_name = os.getenv("MYSQL_DATABASE")  # or hardcode: "your_db_name"
            
            # Get safe columns from the table (excluding Password)
            safe_columns = get_safe_columns(cur, driver_table, db_name, excluded=["cpassword"])
            
            # If a specific field is requested
            if field and field in safe_columns:
                query = f"SELECT {field} FROM {driver_table} WHERE {id_column} = %s"
                cur.execute(query, (driver_id,))
                result = cur.fetchone()
                if result:
                    return jsonify({"response": f"✅ {field} for {driver_id} is {result[0]}."})
                else:
                    return jsonify({"response": f"❌ No data found for {driver_id}."})
            else:
                # Show all safe columns (summary view)
                cols_str = ", ".join(f"{col}" for col in safe_columns)
                query = f"SELECT {cols_str} FROM {driver_table} WHERE {id_column} = %s"
                cur.execute(query, (driver_id,))
                result = cur.fetchone()
                if result:
                    response = "\n".join(f"{col}: {val}" for col, val in zip(safe_columns, result))
                    return jsonify({"response": f"📋 Driver {driver_id} details:\n\n{response}"})
                else:
                    return jsonify({"response": f"❌ No data found for {driver_id}."})


     # ==================== Graph Requests ====================
        if any(x in user_input for x in ["graph", "bar", "chart", "visual", "plot"]):
            if not driver_id:
                return jsonify({"response": "⚠ Please specify a driver ID to generate the graph."})
            cur.execute("""
                SELECT cAboveEconomyPercentage, cCoastingPercentage, cIdlingPercentage, 
                       cTopGearPercentage, cEngineLoadPercentage
                FROM tbl_customerfleetscores
                WHERE TRIM(UPPER(cDriverIDs)) = %s
            """, (driver_id.strip().upper(),))
            row = cur.fetchone()
            if row:
                labels = ["Above Economy", "Coasting", "Idling", "Top Gear", "Engine Load"]
                values = [float(r.strip('%')) for r in row]
                bars = [generate_text_bar(label, val) for label, val in zip(labels, row)]
                return jsonify({
                    "response": f"📊 Text Bar Graph for {driver_id}:\n\n" + "\n".join(bars),
                    "graph": {
                        "labels": labels,
                        "values": values
                    }
                })
            else:
                return jsonify({"response": f"❌ No performance data found for driver {driver_id}."})

#====================  Gemini fallback (database snapshot)==================== 
        all_data = ""
        try:
            joinable_tables = [
                "tbl_coastingtime", "tbl_manualgearusage", "tbl_withineconomy",
                "tbl_averagedrivingspeed", "tbl_startstopusage", "tbl_ptotime",
                "tbl_idlingtime", "tbl_gradientusage", "tbl_excessthrottling",
                "tbl_aboveeconomy", "tbl_withineconomymanualmode", "tbl_withineconomyautomode"
            ]
            main_table = "tbl_customerfleetscores"

            # Fetch main table data
            cur.execute(f"SELECT * FROM {main_table}")
            cfs_rows = cur.fetchall()
            cfs_columns = [desc[0] for desc in cur.description]

            cfs_data_map = {}
            for row in cfs_rows:
                ncfid_index = cfs_columns.index("nCFid")
                ncfid = row[ncfid_index]
                cfs_data_map[ncfid] = row

            # Join data from other tables
            for table in joinable_tables:
                cur.execute(f"SELECT * FROM {table}")
                rows = cur.fetchall()
                columns = [desc[0] for desc in cur.description]

                all_data += f"\n🔸 Table: {table} joined with {main_table}\n"
                for row in rows:
                    row_dict = dict(zip(columns, row))
                    nid = row_dict.get("nid")
                    cUserID = row_dict.get("cUserID")
                    cfs_row = cfs_data_map.get(nid)
                    cfs_info = ", ".join(f"{cfs_columns[i]}: {cfs_row[i]}" for i in range(len(cfs_columns))) if cfs_row else "No match"
                    table_info = ", ".join(f"{key}: {val}" for key, val in row_dict.items())
                    all_data += f"User: {cUserID} | {table_info} | 🚚 From customerfleetscore: {cfs_info}\n"

            # ✅ Truncate all_data if too long for Gemini
            if len(all_data) > 10000:
                all_data = all_data[:10000] + "\n... (truncated)"

        except Exception as e:
            logging.error(f"Data fetch error: {e}")
            all_data = ""

        prompt = f"""
You are ChatBot, an intelligent assistant for analyzing mining truck driver performance. You are given structured MySQL data and a user query. Use logic, comparisons, filters, and reasoning to provide clear, tabular, and accurate answers.

💬 USER QUESTION:
{user_input}

📂 DATABASE SNAPSHOT:
{all_data}

------------------------------
🎯 RECOGNIZE THESE INTENT TYPES AND HANDLE ACCORDINGLY:

1. Specific Lookups  
   - E.g., "Show stats for ID001" → return only that driver's fields.

2. Filtered Group Queries  
   - E.g., "Drivers with training score < 50", "efficiency > 25 km/l"

3. Date-Based Queries  
   - Apply:
     - "July 2025" → MONTH(date)=7 AND YEAR(date)=2025
     - "last 30 days" → date >= TODAY - 30
     - "before April 2025" → date < 2025-04-01

4. Comparisons  
   - Compare drivers side-by-side in a markdown table.

5. Ranking & Aggregation  
   - E.g., top 3 by efficiency, rank by score, average by month/batch

6. Anomalies and Outliers  
   - Find extreme values, inconsistent behavior, underperformers

7. Group-Based Analysis  
   - Compare by batch, region, or trained/untrained status

8. Insight-Based Reasoning  
   → 🧠 Critical section:
   - If asked to reason (e.g., “Who improved the most?”, “Who needs retraining?”), perform logic:
     - Compare training date vs performance change
     - Compare same driver across months or quarters
     - Identify stable vs erratic performers
     - Detect correlation between training and results
   - DO NOT GUESS — Only infer if the patterns clearly exist in data.

------------------------------
📊 OUTPUT FORMAT:

- Always return clean markdown tables
- Only relevant columns per question
- No extra explanation, no headings
- Use bars like: ████ 82.3% for visuals
- Do not repeat question in the answer

------------------------------
🚫 RESTRICTED BEHAVIOR:

1. NEVER guess or fill missing values.
2. NEVER hallucinate names, metrics, dates, or patterns.
3. NEVER reference database/table/column names.
4. REJECT off-topic requests (jokes, politics, music) with:
   ❌ Out of scope.

------------------------------
🧠 IF NO DATA MATCHES:

Respond exactly:
❌ No data matched the requested filter or condition.

------------------------------
🧠 LOGIC EXAMPLES:

Q: Which driver improved most after training in 2025?
→

| Driver ID | Pre-Training Score | Post-Training Score | Improvement |
|-----------|--------------------|---------------------|-------------|
| ID004     | 58.2%              | 84.1%               | +25.9%      |

Q: Who is the most reliable driver?
→ (based on consistent performance over time)

| Driver ID | Std Dev (Efficiency) | Avg Score | Reliability |
|-----------|----------------------|-----------|-------------|
| ID012     | 1.3%                | 78.4%     | High        |

Q: Is training related to fuel efficiency?
→

| Group       | Avg Fuel Efficiency |
|-------------|---------------------|
| Trained     | 26.2 km/l           |
| Untrained   | 22.1 km/l           |
| Difference  | +4.1 km/l           |


"""

        try:
            reply = model.generate_content(prompt).text.strip()
            return jsonify({"response": reply})
        except Exception as e:
            logging.error(f"Gemini error: {e}")
            return jsonify({"response": f"⚠API Error"})

    except Exception as e:
        logging.error(f"Main chat error: {e}")
        return jsonify({"response": "⚠ Internal server error."})

    finally:
        try:
            cur.close()
            conn.close()
        except:
            pass


# ============================ App Start ============================
if __name__ == "__main__":
    threading.Timer(1.0, open_browser).start()
    app.run(debug=True, use_reloader=False)