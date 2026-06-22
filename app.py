from flask import Flask, render_template, request, redirect, session, send_file, send_from_directory
import numpy as np
import tensorflow as tf
from PIL import Image
import mysql.connector
import os
import cv2
import shutil
from flask import render_template, request, redirect, url_for, flash, session
import re, random
from datetime import datetime, timedelta
from werkzeug.security import generate_password_hash
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image as RLImage
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import inch

import re
import random
from datetime import datetime, timedelta

from flask import Flask, render_template, request, redirect, session, url_for
from werkzeug.security import generate_password_hash

import smtplib
from email.mime.text import MIMEText

app = Flask(__name__)
app.secret_key = "brain_tumor_secret"

# -----------------------------
# Paths
# -----------------------------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Static folder
STATIC_FOLDER = os.path.join(BASE_DIR, "static")

# Create folders inside static
UPLOAD_FOLDER = os.path.join(STATIC_FOLDER, "uploads")
ENHANCED_FOLDER = os.path.join(STATIC_FOLDER, "enhanced")
DATASET_FOLDER = os.path.join(BASE_DIR, "dataset")

# Create folders if not exist
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(ENHANCED_FOLDER, exist_ok=True)

# Flask config
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["ENHANCED_FOLDER"] = ENHANCED_FOLDER
# -----------------------------
# Model
# -----------------------------
model = tf.keras.models.load_model("model/model.h5", compile=False)
print("\n------ MODEL LAYERS ------")
for layer in model.layers:
    print(layer.name)
print("--------------------------\n")
classes = ["glioma_tumor","meningioma_tumor","no_tumor","pituitary_tumor"]
tumor_info = {
    "glioma_tumor": {
        "symptoms": [
            "Headache",
            "Nausea and vomiting",
            "Seizures",
            "Blurred vision"
        ],
        "suggestions": [
            "Consult neurologist immediately",
            "MRI scan recommended",
            "Possible surgery or radiation therapy",
            "Medication for symptom control"
        ]
    },
    "meningioma_tumor": {
        "symptoms": [
            "Vision problems",
            "Hearing loss",
            "Memory loss",
            "Seizures"
        ],
        "suggestions": [
            "Regular monitoring",
            "Surgery if needed",
            "Radiation therapy"
        ]
    },
    "pituitary_tumor": {
        "symptoms": [
            "Hormonal imbalance",
            "Vision issues",
            "Headache"
        ],
        "suggestions": [
            "Hormone therapy",
            "Surgery if severe",
            "Consult endocrinologist"
        ]
    },
    "no_tumor": {
        "symptoms": [
            "No abnormal symptoms detected"
        ],
        "suggestions": [
            "Maintain healthy lifestyle",
            "Regular checkups"
        ]
    }
}
# -----------------------------
# DB
# -----------------------------
def get_db():
    return mysql.connector.connect(
        host="localhost",
        user="root",
        password="Ramya@1006",
        database="brain_tumor_db",
        port="3307"
    )

# Create prediction table
def create_prediction_table():
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS predictions(
        id INT AUTO_INCREMENT PRIMARY KEY,
        username VARCHAR(100),
        original_image VARCHAR(255),
        enhanced_image VARCHAR(255),
        result VARCHAR(100),
        confidence FLOAT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    conn.commit()
    cursor.close()
    conn.close()

create_prediction_table()

# -----------------------------
# Enhancement (ESRGAN-like)
# -----------------------------
def enhance_image(input_path, output_path):

    img = cv2.imread(input_path)

    # Resize for better visualization
    img = cv2.resize(img, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)

    # Convert to grayscale
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    # Apply CLAHE contrast enhancement
    clahe = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8,8))
    enhanced = clahe.apply(gray)

    # Threshold to detect tumor region
    _, thresh = cv2.threshold(enhanced, 180, 255, cv2.THRESH_BINARY)

    # Remove noise
    kernel = np.ones((3,3), np.uint8)
    mask = cv2.morphologyEx(thresh, cv2.MORPH_OPEN, kernel)

    # Find tumor contours
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    # Draw contours on image
    highlighted = img.copy()
    cv2.drawContours(highlighted, contours, -1, (0,0,255), 2)

    # Save enhanced image
    cv2.imwrite(output_path, highlighted)
    
#Email Sending Function
EMAIL_ADDRESS = "sandaramya58@gmail.com"
EMAIL_PASSWORD = "hveunwgnjferndbm"

def send_otp_email(to_email, otp):
    msg = MIMEText(f"Your OTP is: {otp}. It will expire in 2 minutes.")
    msg["Subject"] = "OTP Verification"
    msg["From"] = EMAIL_ADDRESS
    msg["To"] = to_email

    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
        server.login(EMAIL_ADDRESS, EMAIL_PASSWORD)
        server.send_message(msg)

# -----------------------------
# Routes
# -----------------------------
@app.route("/")
def home():
    return render_template("home.html")

# -----------------------------
# Register
# -----------------------------

from flask import flash

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":

        full_name = request.form["full_name"]
        email = request.form["email"]
        password = request.form["password"]
        country_code = request.form["country_code"]
        mobile = request.form["mobile"]
        address = request.form["address"]

        # Password Validation
        if not re.match(r'^(?=.*[A-Z])(?=.*[a-z])(?=.*\d)(?=.*[@$!%*?&]).{8,}$', password):
            flash("Password must contain uppercase, lowercase, digit, special character & be 8+ characters")
            return redirect(url_for("register"))

        # Email Validation
        if not email.endswith("@gmail.com"):
            flash("Email must end with @gmail.com")
            return redirect(url_for("register"))

        # Country Code Validation
        if not re.match(r'^\+\d{1,3}$', country_code):
            flash("Enter valid country code like +91")
            return redirect(url_for("register"))

        # Mobile Validation
        if not re.match(r'^\d{10}$', mobile):
            flash("Enter exactly 10 digit mobile number")
            return redirect(url_for("register"))

        # Generate OTP
        otp = str(random.randint(100000, 999999))
        expiry_time = datetime.now() + timedelta(minutes=2)

        session["temp_user"] = {
            "full_name": full_name,
            "email": email,
            "password": generate_password_hash(password),
            "country_code": country_code,
            "mobile": mobile,
            "address": address
        }

        session["otp"] = otp
        session["otp_expiry"] = expiry_time.strftime("%Y-%m-%d %H:%M:%S")

        # Send OTP
        send_otp_email(email, otp)

        # ✅ Success message
        flash("OTP has been sent to your registered email ID")

        return redirect(url_for("verify_otp"))

    return render_template("register.html")
# -----------------------------
# -----------------------------
@app.route("/verify_otp", methods=["GET", "POST"])
def verify_otp():

    if "otp" not in session:
        return redirect("/register")

    message = ""

    if request.method == "POST":

        # 🔁 Resend OTP
        if "resend" in request.form:

            otp = str(random.randint(100000, 999999))
            expiry_time = datetime.now() + timedelta(minutes=2)

            session["otp"] = otp
            session["otp_expiry"] = expiry_time.strftime("%Y-%m-%d %H:%M:%S")

            send_otp_email(session["temp_user"]["email"], otp)

            message = "New OTP sent to your email ✅"

        # ✅ Verify OTP
        else:

            user_otp = request.form["otp"]
            expiry_time = datetime.strptime(session["otp_expiry"], "%Y-%m-%d %H:%M:%S")

            if datetime.now() > expiry_time:

                message = "OTP expired ⏱ Please resend OTP"

            elif user_otp == session.get("otp"):

                try:

                    data = session["temp_user"]

                    conn = get_db()
                    cursor = conn.cursor()

                    cursor.execute(
                        "INSERT INTO users(full_name,email,password,country_code,mobile,address) VALUES(%s,%s,%s,%s,%s,%s)",
                        (
                            data["full_name"],
                            data["email"],
                            data["password"],
                            data["country_code"],
                            data["mobile"],
                            data["address"]
                        )
                    )

                    conn.commit()
                    cursor.close()
                    conn.close()

                    session.clear()

                    message = "Registration Successful ✅"

                except Exception as e:
                    print(e)
                    message = "Database error ❌"

            else:
                message = "Invalid OTP ❌"

    return render_template("verify_otp.html", message=message)
# -----------------------------
# -----------------------------

@app.route("/login", methods=["GET","POST"])
def login():

    message = ""

    if request.method == "POST":

        conn = get_db()
        cursor = conn.cursor(dictionary=True)

        cursor.execute(
            "SELECT * FROM users WHERE email=%s",
            (request.form["email"],)
        )

        user = cursor.fetchone()

        cursor.close()
        conn.close()

        if user and check_password_hash(user["password"], request.form["password"]):

            session["email"] = user["email"]
            return redirect("/predict")

        else:
            message = "Invalid Mail ID or Password ❌"

    return render_template("login.html", message=message)
# -----------------------------
# forgot password
# -----------------------------
@app.route("/forgot_password", methods=["GET","POST"])
def forgot_password():

    message = ""

    if request.method == "POST":

        email = request.form["email"]

        conn = get_db()
        cursor = conn.cursor(dictionary=True)

        cursor.execute("SELECT * FROM users WHERE email=%s",(email,))
        user = cursor.fetchone()

        cursor.close()
        conn.close()

        if user:

            otp = str(random.randint(100000,999999))
            expiry = datetime.now() + timedelta(minutes=2)

            session["reset_email"] = email
            session["reset_otp"] = otp
            session["reset_expiry"] = expiry.strftime("%Y-%m-%d %H:%M:%S")

            send_otp_email(email,otp)

            return redirect("/reset_password")

        else:
            message = "Email not registered ❌"

    return render_template("forgot_password.html",message=message)
# -----------------------------
# Reset Password
# -----------------------------
@app.route("/reset_password", methods=["GET","POST"])
def reset_password():

    message = ""
    success = False

    if "reset_otp" not in session:
        return redirect("/forgot_password")

    if request.method == "POST":

        # 🔁 Resend OTP
        if "resend" in request.form:

            otp = str(random.randint(100000,999999))
            expiry = datetime.now() + timedelta(minutes=2)

            session["reset_otp"] = otp
            session["reset_expiry"] = expiry.strftime("%Y-%m-%d %H:%M:%S")

            send_otp_email(session["reset_email"],otp)

            message = "New OTP sent to your email ✅"


        else:

            user_otp = request.form["otp"]
            new_password = request.form["password"]

            expiry = datetime.strptime(session["reset_expiry"],"%Y-%m-%d %H:%M:%S")

            if datetime.now() > expiry:
                message = "OTP expired ⏱ Please resend OTP"

            elif user_otp == session["reset_otp"]:

                try:

                    hashed = generate_password_hash(new_password)

                    conn = get_db()
                    cursor = conn.cursor()

                    cursor.execute(
                    "UPDATE users SET password=%s WHERE email=%s",
                    (hashed,session["reset_email"])
                    )

                    conn.commit()
                    cursor.close()
                    conn.close()

                    session.clear()

                    success = True
                    message = "Password changed successfully ✅"

                except Exception as e:
                    print(e)
                    message = "Database error ❌"

            else:
                message = "Invalid OTP ❌"

    return render_template("reset_password.html", message=message, success=success)
# -----------------------------
# Logout
# -----------------------------
@app.route("/logout")
def logout():
    session.pop("user", None)
    return redirect("/")

# -----------------------------
# Admin Login
# -----------------------------
@app.route("/admin", methods=["GET","POST"])
def admin():
    if request.method == "POST":
        if request.form["admin"] == "admin" and request.form["password"] == "admin123":
            session['admin'] = True
            return redirect('/dashboard')
        else:
            return "Invalid Admin Login"

    return render_template("admin_login.html")

# -----------------------------
# PREDICT (MAIN LOGIC)
# -----------------------------
@app.route("/predict", methods=["GET","POST"])
@app.route("/predict", methods=["GET","POST"])
def predict():

    if "email" not in session:
        return redirect("/login")

    if request.method == "POST":

        file = request.files["image"]
        filename = secure_filename(file.filename)

        upload_path = os.path.join(UPLOAD_FOLDER, filename)
        file.save(upload_path)

        # ---------------------------
        # Image Enhancement
        # ---------------------------
        enhanced_filename = "enhanced_" + filename
        enhanced_path = os.path.join(ENHANCED_FOLDER, enhanced_filename)

        enhance_image(upload_path, enhanced_path)

        # ---------------------------
        # Image Preprocessing
        # ---------------------------
        img = Image.open(upload_path)

        # Convert grayscale or RGBA → RGB
        img = img.convert("RGB")

        # Resize to model input size
        img = img.resize((224,224))

        # Convert to numpy
        img_array = np.array(img)

        # Normalize
        img_array = img_array / 255.0

        # Add batch dimension
        img_array = np.expand_dims(img_array, axis=0)

        # ---------------------------
        # Prediction
        # ---------------------------
        pred = model.predict(img_array)

        index = np.argmax(pred)
        confidence = round(float(np.max(pred)) * 100, 2)

        result = classes[index]

        # ---------------------------
        # Dataset classification
        # ---------------------------
        class_folder = os.path.join(DATASET_FOLDER, result)
        os.makedirs(class_folder, exist_ok=True)

        shutil.copy(upload_path, os.path.join(class_folder, filename))
        shutil.copy(enhanced_path, os.path.join(class_folder, enhanced_filename))

        # ---------------------------
        # Save to Database
        # ---------------------------
        conn = get_db()
        cursor = conn.cursor()

        cursor.execute("""
        INSERT INTO predictions
        (username, image_name, tumor_type, confidence)
        VALUES (%s, %s, %s, %s)
        """, (session["email"], filename, result, confidence))

        conn.commit()
        cursor.close()
        conn.close()

        return render_template(
            "result.html",
            prediction=result,
            confidence=confidence,
            original_image=filename,
            enhanced_image=enhanced_filename
        )

    return render_template("predict.html")
# -----------------------------
# HISTORY
# -----------------------------
@app.route("/history")
def history():
    conn = get_db()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("SELECT * FROM predictions WHERE username=%s",(session["email"],))
    data = cursor.fetchall()

    return render_template("history.html", data=data)

# -----------------------------
# IMAGE ROUTES
# -----------------------------
@app.route('/uploads/<filename>')
def uploaded_file(filename):
    return send_from_directory(UPLOAD_FOLDER, filename)

@app.route('/enhanced/<filename>')
def enhanced_file(filename):
    return send_from_directory(ENHANCED_FOLDER, filename)

# -----------------------------
# PDF REPORT
# -----------------------------
@app.route("/download-report/<original>/<enhanced>/<result>/<confidence>")
def download_report(original, enhanced, result, confidence):

    pdf_path = os.path.join(BASE_DIR, "report.pdf")

    doc = SimpleDocTemplate(pdf_path, pagesize=A4)
    styles = getSampleStyleSheet()
    content = []

    # -----------------------------
    # TITLE
    # -----------------------------
    content.append(Paragraph("🧠 Brain Tumor Detection Report", styles['Title']))
    content.append(Spacer(1, 20))

    # -----------------------------
    # PATIENT INFO
    # -----------------------------
    content.append(Paragraph(f"<b>Patient:</b> {session.get('user', 'Unknown')}", styles['Normal']))
    content.append(Paragraph(f"<b>Tumor Type:</b> {result}", styles['Normal']))
    content.append(Paragraph(f"<b>Confidence:</b> {confidence}%", styles['Normal']))

    content.append(Spacer(1, 20))

    # -----------------------------
    # 🔥 SYMPTOMS & SUGGESTIONS
    # -----------------------------
    info = tumor_info.get(result, {})

    symptoms = info.get("symptoms", ["No data available"])
    suggestions = info.get("suggestions", ["No suggestions available"])

    # Symptoms
    content.append(Paragraph("<b>Symptoms:</b>", styles['Heading2']))
    content.append(Spacer(1, 10))

    for s in symptoms:
        content.append(Paragraph(f"• {s}", styles['Normal']))

    content.append(Spacer(1, 15))

    # Suggestions
    content.append(Paragraph("<b>Medical Suggestions:</b>", styles['Heading2']))
    content.append(Spacer(1, 10))

    for s in suggestions:
        content.append(Paragraph(f"• {s}", styles['Normal']))

    content.append(Spacer(1, 20))

    # -----------------------------
    # 🔥 IMAGES
    # -----------------------------
    try:
        content.append(Paragraph("<b>Original MRI Image:</b>", styles['Heading3']))
        content.append(Spacer(1, 10))

        content.append(
            RLImage(os.path.join(UPLOAD_FOLDER, original), width=3*inch, height=3*inch)
        )

        content.append(Spacer(1, 20))

        content.append(Paragraph("<b>Enhanced MRI Image:</b>", styles['Heading3']))
        content.append(Spacer(1, 10))

        content.append(
            RLImage(os.path.join(ENHANCED_FOLDER, enhanced), width=3*inch, height=3*inch)
        )

    except Exception as e:
        print("Image Error:", e)
        content.append(Paragraph("⚠️ Images not available", styles['Normal']))

    content.append(Spacer(1, 20))

    # -----------------------------
    # NOTE
    # -----------------------------
    content.append(Paragraph(
        "<i>Note: This is an AI-generated report. Please consult a certified doctor.</i>",
        styles['Italic']
    ))

    # Build PDF
    doc.build(content)

    return send_file(pdf_path, as_attachment=True)
# -----------------------------
# Admin Dashboard
# -----------------------------
@app.route("/dashboard")
def dashboard():
    if not session.get("admin"):
        return redirect("/admin")

    conn = get_db()
    cursor = conn.cursor(dictionary=True)

    # -------------------------
    # USERS TABLE
    # -------------------------
    cursor.execute("SELECT * FROM users")
    users = cursor.fetchall()
    total_users = len(users)

    # -------------------------
    # 🔥 LIVE PIE + BAR DATA
    # -------------------------
    cursor.execute("""
    SELECT tumor_type, COUNT(*) as count
    FROM predictions
    GROUP BY tumor_type
    """)
    data = cursor.fetchall()

    labels = [row["tumor_type"] for row in data]
    counts = [row["count"] for row in data]

    # -------------------------
    # 🔥 LINE CHART (DATE-WISE)
    # -------------------------
    cursor.execute("""
    SELECT DATE(prediction_date) as date, COUNT(*) as count
    FROM predictions
    GROUP BY DATE(prediction_date)
    ORDER BY DATE(prediction_date)
    """)
    trend = cursor.fetchall()

    dates = [str(row["date"]) for row in trend]
    values = [row["count"] for row in trend]

    cursor.close()
    conn.close()

    return render_template(
        "dashboard.html",
        users=users,
        total=total_users,
        labels=labels,
        counts=counts,
        dates=dates,
        values=values
    )
# -----------------------------
# Add User (Admin)
# -----------------------------
@app.route("/add-user", methods=["GET", "POST"])
def add_user():
    if not session.get("admin"):
        return redirect("/admin")

    if request.method == "POST":
        conn = get_db()
        cursor = conn.cursor()

        hashed_password = generate_password_hash(request.form["password"])

        cursor.execute(
            "INSERT INTO users(name, username, password, mobile, email) VALUES (%s,%s,%s,%s,%s)",
            (
                request.form["name"],
                request.form["username"],
                hashed_password,
                request.form["mobile"],
                request.form["email"]
            )
        )

        conn.commit()
        cursor.close()
        conn.close()

        return redirect("/dashboard")

    return render_template("add_user.html")
# -----------------------------
# Edit User
# -----------------------------
@app.route("/edit-user/<int:id>", methods=["GET", "POST"])
def edit_user(id):
    if not session.get("admin"):
        return redirect("/admin")

    conn = get_db()
    cursor = conn.cursor(dictionary=True)

    if request.method == "POST":
        cursor.execute(
            "UPDATE users SET name=%s, username=%s, mobile=%s, email=%s WHERE id=%s",
            (
                request.form["name"],
                request.form["username"],
                request.form["mobile"],
                request.form["email"],
                id
            )
        )

        conn.commit()
        cursor.close()
        conn.close()

        return redirect("/dashboard")

    cursor.execute("SELECT * FROM users WHERE id=%s", (id,))
    user = cursor.fetchone()

    cursor.close()
    conn.close()

    return render_template("edit_user.html", user=user)
# -----------------------------
# Delete User
# -----------------------------
@app.route("/delete-user/<int:id>")
def delete_user(id):
    if not session.get("admin"):
        return redirect("/admin")

    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("DELETE FROM users WHERE id=%s", (id,))
    conn.commit()

    cursor.close()
    conn.close()

    return redirect("/dashboard")
# -----------------------------
# Profile Update
# -----------------------------
@app.route("/profile", methods=["GET","POST"])
def profile():

    if "email" not in session:
        return redirect("/login")

    conn = get_db()
    cursor = conn.cursor(dictionary=True)

    message = ""

    if request.method == "POST":

        full_name = request.form["full_name"]
        mobile = request.form["mobile"]
        address = request.form["address"]

        cursor.execute("""
        UPDATE users
        SET full_name=%s, mobile=%s, address=%s
        WHERE email=%s
        """, (full_name, mobile, address, session["email"]))

        conn.commit()

        message = "✅ Profile updated successfully"

    cursor.execute("SELECT * FROM users WHERE email=%s", (session["email"],))
    user = cursor.fetchone()

    cursor.close()
    conn.close()

    return render_template("profile.html", user=user, message=message)
# -----------------------------
# RUN
# -----------------------------
if __name__ == "__main__":
    app.run(debug=True)