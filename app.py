from flask import Flask, render_template, request
from flask_socketio import SocketIO, join_room, leave_room, emit
from collections import defaultdict
from datetime import datetime
import os

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "dev-secret-123")

# Socket.IO server (eventlet or gevent recommended in prod)
socketio = SocketIO(app, cors_allowed_origins="*")

# simple in-memory message store per room: {room_id: [ {sender, text, ts}, ... ]}
ROOMS = defaultdict(list)

@app.route("/")
def index():
    return render_template("index.html")

@socketio.on("join")
def handle_join(data):
    username = (data.get("username") or "anon").strip()
    room = (data.get("room") or "lobby").strip()

    join_room(room)

    # send chat history only to the new user
    emit("history", ROOMS[room], to=request.sid)

    # notify room that someone joined
    emit("system", {"text": f"{username} joined the room."}, to=room)

@socketio.on("leave")
def handle_leave(data):
    username = (data.get("username") or "anon").strip()
    room = (data.get("room") or "lobby").strip()
    leave_room(room)
    emit("system", {"text": f"{username} left the room."}, to=room)

@socketio.on("send_message")
def handle_send_message(data):
    text = (data.get("text") or "").strip()
    sender = (data.get("sender") or "anon").strip()
    room = (data.get("room") or "lobby").strip()
    if not text:
        return

    msg = {
        "sender": sender,
        "text": text,
        "ts": datetime.now().isoformat()
    }

    # append to history
    ROOMS[room].append(msg)
    # broadcast to everyone in the room (including the sender)
    emit("new_message", msg, to=room)

# optional: tiny local “bot” for fun (type: /bot hello)
def bot_reply(user_msg: str) -> str | None:
    msg = user_msg.lower()
    if msg in {"hello", "hi", "hey"}:
        return "hi 👋"
    if "time" in msg: 
        return datetime.now().strftime("it's %I:%M %p").lstrip("0")
    if "date" in msg:
        return datetime.now().strftime("today is %B %d, %Y")
    return None

@socketio.on("send_message_to_bot")
def handle_bot(data):
    text = (data.get("text") or "").strip()
    sender = (data.get("sender") or "anon").strip()
    room = (data.get("room") or "lobby").strip()
    reply = bot_reply(text)
    if reply:
        msg = {"sender": "bot", "text": reply, "ts": datetime.now().isoformat()}
        ROOMS[room].append(msg)
        emit("new_message", msg, to=room)

if __name__ == "__main__":
    import os
    port = int(os.environ.get("PORT", 5000))
    socketio.run(app, host="0.0.0.0", port=port)

