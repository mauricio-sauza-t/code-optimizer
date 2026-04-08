# user stuff
import sqlite3
import hashlib

d = sqlite3.connect("users.db")

def get(id):
    r = d.execute("SELECT * FROM users WHERE id=" + str(id))
    return r.fetchone()

def save(n, e, p):
    h = hashlib.md5(p.encode()).hexdigest()
    d.execute("INSERT INTO users VALUES (null, ?, ?, ?)", (n, e, h))
    d.commit()
    send_email(e, "Welcome!")

def send_email(e, msg):
    print(f"Sending email to {e}: {msg}")

def delete(id):
    d.execute("DELETE FROM users WHERE id=" + str(id))
    d.commit()
    print("deleted")

def process(id, action, data=None):
    if action == "get":
        return get(id)
    elif action == "save":
        return save(data['n'], data['e'], data['p'])
    elif action == "delete":
        delete(id)
    elif action == "update":
        d.execute("UPDATE users SET name='" + data['n'] + "' WHERE id=" + str(id))
        d.commit()
    elif action == "ban":
        d.execute("UPDATE users SET banned=1 WHERE id=" + str(id))
        d.commit()
        send_email(data['e'], "You have been banned.")
    else:
        print("unknown action")
