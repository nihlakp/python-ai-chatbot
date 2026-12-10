
import os
import time

from dotenv import load_dotenv
from google import genai
from flask import Flask, request, jsonify, render_template_string

# Load API key
load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")

if not api_key:
    raise ValueError("Gemini API key is missing!")

# Initialize Gemini client
client = genai.Client(api_key=api_key)

app = Flask(__name__)


# Frontend HTML, CSS and JavaScript
HTML = """
<!DOCTYPE html>
<html>
<head>
    <title>Python AI Chatbot</title>

    <style>
        * {
            box-sizing: border-box;
        }

        body {
            margin: 0;
            padding: 25px;
            background: #0b111b;
            color: #e5e7eb;
            font-family: Arial, sans-serif;
        }

        .container {
            max-width: 1100px;
            margin: auto;
            background: #101923;
            border-radius: 12px;
            padding: 25px;
            min-height: 88vh;
            display: flex;
            flex-direction: column;
        }

        h3 {
            color: #62d6b0;
            margin-top: 0;
            margin-bottom: 25px;
        }

        #chat {
            flex: 1;
            min-height: 65vh;
            max-height: 70vh;
            overflow-y: auto;
            white-space: pre-wrap;
            overflow-wrap: anywhere;
            line-height: 1.8;
            font-size: 16px;
        }

        .input-area {
            display: flex;
            gap: 10px;
            margin-top: 20px;
        }

        input {
            flex: 1;
            min-width: 0;
            padding: 15px;
            border: 1px solid #344454;
            border-radius: 6px;
            background: #1b2836;
            color: white;
            font-size: 16px;
            outline: none;
        }

        input:focus {
            border-color: #62d6b0;
        }

        button {
            padding: 0 25px;
            border: none;
            border-radius: 6px;
            background: #23866c;
            color: white;
            font-size: 16px;
            cursor: pointer;
        }

        button:hover {
            background: #2ba383;
        }

        button:disabled,
        input:disabled {
            opacity: 0.5;
            cursor: not-allowed;
        }

        .status {
            color: #9ca3af;
            font-size: 13px;
            margin-top: 12px;
        }

        @media (max-width: 600px) {
            body {
                padding: 10px;
            }

            .container {
                padding: 15px;
            }

            button {
                padding: 0 15px;
            }
        }
    </style>
</head>

<body>

<div class="container">

    <h3>PYTHON AI CHATBOT</h3>

    <div id="chat">Enter your name:</div>

    <div class="input-area">

        <input
            type="text"
            id="message"
            placeholder="Enter your name..."
            autocomplete="off"
            autofocus
        >

        <button id="sendBtn" onclick="sendMessage()">
            Send
        </button>

    </div>

    <div class="status" id="status"></div>

</div>

<script>

    const chat = document.getElementById("chat");
    const input = document.getElementById("message");
    const sendBtn = document.getElementById("sendBtn");
    const statusText = document.getElementById("status");

    let userName = "";
    let history = [];
    let chatStarted = false;
    let chatEnded = false;
    let waiting = false;

    async function sendMessage() {

        const message = input.value.trim();

        if (!message || waiting || chatEnded) {
            return;
        }

        input.value = "";

        // Ask for the user's name first
        if (!chatStarted) {

            userName = message;

            chat.textContent =
                "Welcome, " + userName + "!\\n" +
                "Ask me anything. Type 'exit' to quit.\\n\\n";

            chatStarted = true;

            input.placeholder = "Type your message...";
            input.focus();

            return;
        }

        // Display user's message
        chat.textContent +=
            userName + ": " + message + "\\n\\n";

        // Exit command
        if (message.toLowerCase() === "exit") {

            chat.textContent +=
                "Thank you for using the chatbot, " +
                userName + "!\\n";

            chatEnded = true;

            input.disabled = true;
            sendBtn.disabled = true;

            statusText.textContent = "Chat ended.";

            return;
        }

        waiting = true;
        sendBtn.disabled = true;
        statusText.textContent = "AI is thinking...";

        try {

            const response = await fetch("/chat", {

                method: "POST",

                headers: {
                    "Content-Type": "application/json"
                },

                body: JSON.stringify({
                    message: message,
                    history: history
                })

            });

            const data = await response.json();

            if (!response.ok) {
                throw new Error(
                    data.error || "Something went wrong."
                );
            }

            // Display AI response
            chat.textContent +=
                "AI:\\n" + data.reply + "\\n\\n";

            // Save conversation history
            history.push({
                role: "user",
                text: message
            });

            history.push({
                role: "assistant",
                text: data.reply
            });

        } catch (error) {

            chat.textContent +=
                "AI:\\nError: " + error.message + "\\n\\n";

        }

        waiting = false;
        sendBtn.disabled = false;
        statusText.textContent = "";

        chat.scrollTop = chat.scrollHeight;
        input.focus();

    }

    // Enter key support
    input.addEventListener("keydown", function(event) {

        if (event.key === "Enter") {
            sendMessage();
        }

    });

</script>

</body>
</html>
"""


# Home page
@app.route("/")
def home():

    return render_template_string(HTML)


# Chat API
@app.route("/chat", methods=["POST"])
def chat_response():

    try:

        data = request.get_json()

        question = data.get("message", "").strip()
        history = data.get("history", [])

        if not question:
            return jsonify({
                "error": "Please enter a message."
            }), 400

        # Prepare previous conversation
        conversation = ""

        for item in history:

            role = item.get("role", "")
            text = item.get("text", "")

            if role == "user":
                conversation += f"User: {text}\n"

            elif role == "assistant":
                conversation += f"AI: {text}\n"

        # Add current question
        conversation += f"User: {question}\nAI:"

        # Gemini API with automatic retry
        for attempt in range(3):

            try:

                response = client.interactions.create(
                    model="gemini-3.8-flash",
                    input=conversation
                )

                return jsonify({
                    "reply": response.output_text
                })

            except Exception as error:

                error_message = str(error)

                # Retry temporary 503 errors
                if "503" in error_message and attempt < 2:

                    wait_time = 2 ** (attempt + 2)

                    print(
                        f"Gemini is busy. Retrying in {wait_time} seconds..."
                    )

                    time.sleep(wait_time)

                else:
                    raise error

    except Exception as error:

        print("Chatbot error:", error)

        return jsonify({
            "error": str(error)
        }), 500


# Run Flask application
if __name__ == "__main__":

    app.run(
        host="127.0.0.1",
        port=5000,
        debug=True
    )
