from flask import Flask, request, jsonify, render_template, session
import pandas as pd
import os
from dotenv import load_dotenv
import uuid
import google.generativeai as genai
from io import StringIO
import contextlib

# Load environment variables from .env file
load_dotenv()

app = Flask(__name__)
# Secret key is needed for session management
app.secret_key = os.urandom(24) 

# Configure Google Gemini with your API Key
google_api_key = os.getenv("GOOGLE_API_KEY")
if not google_api_key:
    raise ValueError("GOOGLE_API_KEY is not set in the .env file.")
genai.configure(api_key=google_api_key)

# Create an 'uploads' directory if it doesn't exist
UPLOAD_FOLDER = 'uploads'
if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)

@app.route('/')
def index():
    """Serve the main HTML page."""
    session.clear()
    return render_template('index.html')

@app.route('/upload', methods=['POST'])
def handle_upload():
    """Handle CSV file upload by saving it to the server."""
    if 'csvFile' not in request.files:
        return jsonify({'status': 'error', 'message': 'No file part'}), 400

    file = request.files['csvFile']
    if file.filename == '':
        return jsonify({'status': 'error', 'message': 'No selected file'}), 400

    try:
        filename = f"{uuid.uuid4()}.csv"
        filepath = os.path.join(UPLOAD_FOLDER, filename)
        file.save(filepath)
        session['filepath'] = filepath
        
        df = pd.read_csv(filepath)
        
        summary = {
            'status': 'success',
            'filename': file.filename,
            'shape': df.shape
        }
        return jsonify(summary)
    except Exception as e:
        app.logger.error(f"Error during file upload: {e}")
        return jsonify({'status': 'error', 'message': f'Failed to process CSV: {e}'}), 500

@app.route('/analyze', methods=['POST'])
def analyze_query():
    """
    Analyzes the user's query by having Gemini generate Python code,
    which is then executed to get the answer.
    """
    if 'filepath' not in session or not os.path.exists(session['filepath']):
        return jsonify({'response': 'File not found. Please upload a CSV file first.'}), 400

    query = request.json.get('query', '')
    if not query:
        return jsonify({'response': 'Query cannot be empty.'}), 400

    try:
        filepath = session['filepath']
        df = pd.read_csv(filepath)

        # Get the first 5 rows as a string for context
        df_head = df.head().to_string()

        # Create the prompt for the AI to generate code
        prompt = f"""
        You are a data analysis expert. Your task is to generate a short, executable Python code snippet to answer the user's question about the provided pandas DataFrame.

        CONTEXT:
        The pandas DataFrame is available in a variable named `df`.
        The first 5 rows of the DataFrame are:
        {df_head}

        RULES:
        1.  Your code must use the `df` variable.
        2.  Your code must end with a `print()` statement to output the final answer.
        3.  Do NOT include any explanations, comments, or introductory text.
        4.  Do NOT use any libraries other than pandas.
        5.  Do NOT use backticks (```) or the word "python" in your response.
        6.  For plotting, DO NOT use matplotlib. Instead, print a string that says: "PLOT_REQUEST: A bar chart showing [describe the chart]".

        USER'S QUESTION: "{query}"

        PYTHON CODE:
        """

        # Ask Gemini to generate the code
        model = genai.GenerativeModel('gemini-pro-latest')
        response = model.generate_content(prompt)
        code_to_execute = response.text.strip()
        
        app.logger.info(f"Generated code:\n{code_to_execute}")

        # Execute the generated code and capture the output
        # WARNING: Executing AI-generated code has security risks.
        # This is acceptable for a local project but not for a public-facing production application.
        output_buffer = StringIO()
        with contextlib.redirect_stdout(output_buffer):
            # Make the 'df' variable available to the exec function
            local_vars = {'df': df}
            exec(code_to_execute, {'pd': pd}, local_vars)
        
        answer = output_buffer.getvalue().strip()
        
        if not answer:
            answer = "The code executed successfully, but produced no output. Please try rephrasing your question."

        return jsonify({'response': answer})

    except Exception as e:
        app.logger.error(f"Code Interpreter Error: {e}")
        error_message = f"I encountered an error trying to answer your question:\n\n`{e}`\n\nPlease try asking in a different way."
        return jsonify({'response': error_message})

if __name__ == '__main__':
    app.run(debug=True)