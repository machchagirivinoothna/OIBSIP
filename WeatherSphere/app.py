
import os
import re
import sqlite3
import secrets
import hmac

from functools import wraps
from datetime import datetime, date

import requests

from flask import (
    Flask, render_template, jsonify, request,
    redirect, url_for, session, flash, g
)

from werkzeug.security import (
    generate_password_hash,
    check_password_hash
)


# ==========================================
# FLASK CONFIGURATION
# ==========================================

app = Flask(__name__)

app.config["SECRET_KEY"] = os.environ.get(
    "WEATHERSPHERE_SECRET_KEY",
    "development-only-change-this-secret-before-deployment"
)

app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = False

DATABASE = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "weathersphere.db"
)


# ==========================================
# DATABASE CONNECTION
# ==========================================

def get_db():

    if "db" not in g:
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row

    return g.db


@app.teardown_appcontext
def close_db(error=None):

    db = g.pop("db", None)

    if db is not None:
        db.close()


def initialize_database():

    with sqlite3.connect(DATABASE) as db:

        db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                password TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        db.commit()


initialize_database()


# ==========================================
# CSRF PROTECTION
# ==========================================

@app.context_processor
def inject_csrf_token():

    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_hex(32)

    return {
        "csrf_token": session["csrf_token"]
    }


def validate_csrf():

    submitted_token = request.form.get("csrf_token", "")
    actual_token = session.get("csrf_token", "")

    return (
        bool(actual_token)
        and bool(submitted_token)
        and hmac.compare_digest(
            actual_token,
            submitted_token
        )
    )


# ==========================================
# LOGIN PROTECTION
# ==========================================

@app.before_request
def protect_dashboard():

    public_endpoints = [
        "login",
        "register",
        "static"
    ]

    if request.endpoint in public_endpoints:
        return

    if "user_id" not in session:

        if request.path.startswith("/api/"):
            return jsonify({
                "error": "Please log in to access this feature."
            }), 401

        return redirect(url_for("login"))


@app.context_processor
def inject_user():

    return {
        "logged_in_user": session.get("user_name")
    }


# ==========================================
# REGISTRATION
# ==========================================

@app.route("/register", methods=["GET", "POST"])
def register():

    if "user_id" in session:
        return redirect(url_for("home"))

    if request.method == "POST":

        if not validate_csrf():
            flash("Invalid form submission. Please try again.", "error")
            return redirect(url_for("register"))

        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get(
            "confirm_password", ""
        )

        if not name or not email or not password:
            flash("Please complete all required fields.", "error")
            return redirect(url_for("register"))

        if len(name) > 80:
            flash("Name must be 80 characters or fewer.", "error")
            return redirect(url_for("register"))

        if len(email) > 254 or not re.fullmatch(
            r"[^@\s]+@[^@\s]+\.[^@\s]+", email
        ):
            flash("Please enter a valid email address.", "error")
            return redirect(url_for("register"))

        if len(password) < 8:
            flash("Password must contain at least 8 characters.", "error")
            return redirect(url_for("register"))

        if password != confirm_password:
            flash("Passwords do not match.", "error")
            return redirect(url_for("register"))

        hashed_password = generate_password_hash(password)

        db = get_db()

        try:

            db.execute("""
                INSERT INTO users (name, email, password)
                VALUES (?, ?, ?)
            """, (name, email, hashed_password))

            db.commit()

            flash(
                "Account created successfully! Please log in.",
                "success"
            )

            return redirect(url_for("login"))

        except sqlite3.IntegrityError:

            flash(
                "An account with this email already exists.",
                "error"
            )

            return redirect(url_for("register"))

    return render_template("register.html")


# ==========================================
# LOGIN
# ==========================================

@app.route("/login", methods=["GET", "POST"])
def login():

    if "user_id" in session:
        return redirect(url_for("home"))

    if request.method == "POST":

        if not validate_csrf():
            flash("Invalid form submission. Please try again.", "error")
            return redirect(url_for("login"))

        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        db = get_db()

        user = db.execute("""
            SELECT * FROM users
            WHERE email = ?
        """, (email,)).fetchone()

        if user and check_password_hash(
            user["password"], password
        ):

            session.clear()

            session["user_id"] = user["id"]
            session["user_name"] = user["name"]
            session["user_email"] = user["email"]
            session["csrf_token"] = secrets.token_hex(32)

            return redirect(url_for("home"))

        flash(
            "Incorrect email or password. Please try again.",
            "error"
        )

        return redirect(url_for("login"))

    return render_template("login.html")


# ==========================================
# LOGOUT
# ==========================================

@app.route("/logout", methods=["POST"])
def logout():

    if not validate_csrf():
        return "Invalid form submission.", 400

    session.clear()

    flash("You have been logged out successfully.", "success")

    return redirect(url_for("login"))


# ==========================================
# CITY COORDINATES
# ==========================================

def get_city_coordinates(city):

    geo_url = "https://geocoding-api.open-meteo.com/v1/search"

    geo_params = {
        "name": city,
        "count": 1,
        "language": "en",
        "format": "json"
    }

    response = requests.get(
        geo_url, params=geo_params, timeout=15
    )

    response.raise_for_status()

    data = response.json()

    if not data.get("results"):
        return None

    return data["results"][0]


# ==========================================
# HOME PAGE
# ==========================================

@app.route("/")
def home():

    return render_template("index.html")


# ==========================================
# CURRENT WEATHER API
# ==========================================

@app.route("/api/weather")
def get_weather():

    city = request.args.get("city", "Hyderabad")

    try:

        location = get_city_coordinates(city)

        if not location:
            return jsonify({
                "error": "City not found. Please try another city."
            }), 404

        latitude = location["latitude"]
        longitude = location["longitude"]

        weather_url = "https://api.open-meteo.com/v1/forecast"

        weather_params = {
            "latitude": latitude,
            "longitude": longitude,
            "current": (
                "temperature_2m,"
                "relative_humidity_2m,"
                "apparent_temperature,"
                "is_day,"
                "precipitation,"
                "weather_code,"
                "surface_pressure,"
                "wind_speed_10m"
            ),
            "daily": "sunrise,sunset",
            "timezone": "auto"
        }

        response = requests.get(
            weather_url, params=weather_params, timeout=15
        )

        response.raise_for_status()

        data = response.json()

        result = {
            "city": location["name"],
            "country": location.get("country", ""),
            "temperature": data["current"]["temperature_2m"],
            "humidity": data["current"]["relative_humidity_2m"],
            "wind_speed": data["current"]["wind_speed_10m"],
            "pressure": data["current"]["surface_pressure"],
            "feels_like": data["current"]["apparent_temperature"],
            "weather_code": data["current"]["weather_code"],
            "is_day": data["current"]["is_day"],
            "sunrise": data["daily"]["sunrise"][0],
            "sunset": data["daily"]["sunset"][0]
        }

        return jsonify(result)

    except requests.RequestException:
        return jsonify({
            "error": "Unable to connect to the weather service."
        }), 503

    except (KeyError, IndexError, TypeError):
        return jsonify({
            "error": "Weather information is temporarily unavailable."
        }), 500


# ==========================================
# 7-DAY AND HOURLY FORECAST API
# ==========================================

@app.route("/api/forecast")
def get_forecast():

    city = request.args.get("city", "Hyderabad")

    try:

        location = get_city_coordinates(city)

        if not location:
            return jsonify({"error": "City not found"}), 404

        forecast_url = "https://api.open-meteo.com/v1/forecast"

        params = {
            "latitude": location["latitude"],
            "longitude": location["longitude"],
            "daily": (
                "weather_code,"
                "temperature_2m_max,"
                "temperature_2m_min,"
                "precipitation_probability_max,"
                "sunrise,"
                "sunset"
            ),
            "hourly": (
                "temperature_2m,"
                "precipitation_probability,"
                "relative_humidity_2m,"
                "weather_code,"
                "wind_speed_10m"
            ),
            "forecast_days": 7,
            "timezone": "auto"
        }

        response = requests.get(
            forecast_url, params=params, timeout=15
        )

        response.raise_for_status()

        data = response.json()

        result = {
            "city": location["name"],
            "country": location.get("country", ""),
            "daily": data["daily"],
            "hourly": data["hourly"]
        }

        return jsonify(result)

    except requests.RequestException:
        return jsonify({
            "error": "Unable to connect to forecast service"
        }), 503

    except (KeyError, IndexError, TypeError):
        return jsonify({
            "error": "Forecast information unavailable"
        }), 500


# ==========================================
# MAP CLICK WEATHER API
# ==========================================

@app.route("/api/weather-by-coordinates")
def weather_by_coordinates():

    latitude = request.args.get("lat")
    longitude = request.args.get("lon")

    if latitude is None or longitude is None:
        return jsonify({
            "error": "Coordinates are required"
        }), 400

    try:

        latitude = float(latitude)
        longitude = float(longitude)

        if not (-90 <= latitude <= 90):
            return jsonify({"error": "Invalid latitude"}), 400

        if not (-180 <= longitude <= 180):
            return jsonify({"error": "Invalid longitude"}), 400

        url = "https://api.open-meteo.com/v1/forecast"

        params = {
            "latitude": latitude,
            "longitude": longitude,
            "current": (
                "temperature_2m,"
                "relative_humidity_2m,"
                "apparent_temperature,"
                "weather_code,"
                "wind_speed_10m"
            ),
            "timezone": "auto"
        }

        response = requests.get(
            url, params=params, timeout=15
        )

        response.raise_for_status()

        data = response.json()
        current = data["current"]

        result = {
            "latitude": latitude,
            "longitude": longitude,
            "temperature": current["temperature_2m"],
            "humidity": current["relative_humidity_2m"],
            "feels_like": current["apparent_temperature"],
            "wind_speed": current["wind_speed_10m"],
            "weather_code": current["weather_code"]
        }

        return jsonify(result)

    except ValueError:
        return jsonify({"error": "Invalid coordinates"}), 400

    except requests.RequestException:
        return jsonify({"error": "Weather service unavailable"}), 503

    except (KeyError, TypeError):
        return jsonify({
            "error": "Weather information unavailable"
        }), 500


# ==========================================
# AIR QUALITY CATEGORY
# ==========================================

def get_aqi_category(aqi):

    if aqi is None:
        return "Unavailable"

    if aqi <= 50:
        return "Good"

    elif aqi <= 100:
        return "Moderate"

    elif aqi <= 150:
        return "Unhealthy for Sensitive Groups"

    elif aqi <= 200:
        return "Unhealthy"

    elif aqi <= 300:
        return "Very Unhealthy"

    else:
        return "Hazardous"


# ==========================================
# AIR QUALITY API
# ==========================================

@app.route("/api/air-quality")
def get_air_quality():

    city = request.args.get("city", "Hyderabad")

    try:

        location = get_city_coordinates(city)

        if not location:
            return jsonify({"error": "City not found"}), 404

        latitude = location["latitude"]
        longitude = location["longitude"]

        air_url = (
            "https://air-quality-api.open-meteo.com/v1/air-quality"
        )

        air_params = {
            "latitude": latitude,
            "longitude": longitude,
            "current": (
                "us_aqi,"
                "pm2_5,"
                "pm10,"
                "carbon_monoxide,"
                "nitrogen_dioxide"
            ),
            "timezone": "auto"
        }

        response = requests.get(
            air_url, params=air_params, timeout=15
        )

        response.raise_for_status()

        data = response.json()
        current = data["current"]

        aqi = current.get("us_aqi")

        result = {
            "city": location["name"],
            "country": location.get("country", ""),
            "aqi": aqi,
            "category": get_aqi_category(aqi),
            "pm2_5": current.get("pm2_5"),
            "pm10": current.get("pm10"),
            "carbon_monoxide": current.get("carbon_monoxide"),
            "nitrogen_dioxide": current.get("nitrogen_dioxide"),
            "time": current.get("time")
        }

        return jsonify(result)

    except requests.RequestException:
        return jsonify({
            "error": "Unable to connect to the air quality service."
        }), 503

    except (KeyError, TypeError):
        return jsonify({
            "error": "Air quality information is unavailable."
        }), 500


# ==========================================
# UV INDEX CATEGORY
# ==========================================

def get_uv_category(uv):

    if uv is None:
        return "Unavailable"

    if uv < 3:
        return "Low"

    elif uv < 6:
        return "Moderate"

    elif uv < 8:
        return "High"

    elif uv < 11:
        return "Very High"

    else:
        return "Extreme"


# ==========================================
# UV PROTECTION RECOMMENDATIONS
# ==========================================

def get_uv_recommendations(uv):

    if uv is None:
        return [
            "UV information is currently unavailable."
        ]

    if uv < 3:
        return [
            "UV risk is low.",
            "Normal sun protection is generally sufficient."
        ]

    elif uv < 6:
        return [
            "Wear sunglasses and apply sunscreen when outdoors.",
            "Consider shade during midday."
        ]

    elif uv < 8:
        return [
            "Wear protective clothing and sunglasses.",
            "Apply broad-spectrum sunscreen.",
            "Seek shade during midday hours."
        ]

    elif uv < 11:
        return [
            "Avoid prolonged direct sunlight around midday.",
            "Wear protective clothing, a hat and sunglasses.",
            "Apply and reapply broad-spectrum sunscreen."
        ]

    else:
        return [
            "Avoid direct sunlight during peak UV hours where possible.",
            "Stay in shaded or covered areas.",
            "Use protective clothing, a hat and sunglasses.",
            "Apply and reapply broad-spectrum sunscreen."
        ]


# ==========================================
# UV INDEX API
# ==========================================

@app.route("/api/uv-index")
def get_uv_index():

    city = request.args.get("city", "Hyderabad")

    try:

        location = get_city_coordinates(city)

        if not location:
            return jsonify({"error": "City not found"}), 404

        latitude = location["latitude"]
        longitude = location["longitude"]

        uv_url = "https://api.open-meteo.com/v1/forecast"

        uv_params = {
            "latitude": latitude,
            "longitude": longitude,
            "current": "uv_index",
            "daily": "uv_index_max",
            "forecast_days": 7,
            "timezone": "auto"
        }

        response = requests.get(
            uv_url, params=uv_params, timeout=15
        )

        response.raise_for_status()

        data = response.json()

        current = data.get("current", {})
        daily = data.get("daily", {})

        uv = current.get("uv_index")

        result = {
            "city": location["name"],
            "country": location.get("country", ""),
            "uv_index": uv,
            "category": get_uv_category(uv),
            "recommendations": get_uv_recommendations(uv),
            "current_time": current.get("time"),
            "daily": {
                "time": daily.get("time", []),
                "uv_index_max": daily.get("uv_index_max", [])
            }
        }

        return jsonify(result)

    except requests.RequestException:
        return jsonify({
            "error": "Unable to connect to the UV service."
        }), 503

    except (KeyError, TypeError):
        return jsonify({
            "error": "UV information is temporarily unavailable."
        }), 500


# ==========================================
# HISTORICAL WEATHER API
# ==========================================

@app.route("/api/historical-weather")
def get_historical_weather():

    city = request.args.get("city", "Hyderabad")
    selected_date = request.args.get("date")

    if not selected_date:
        return jsonify({
            "error": "Please select a date."
        }), 400

    try:

        historical_date = datetime.strptime(
            selected_date, "%Y-%m-%d"
        ).date()

        if historical_date > date.today():
            return jsonify({
                "error": "Future dates are not supported. Please select a past date."
            }), 400

        location = get_city_coordinates(city)

        if not location:
            return jsonify({
                "error": "City not found."
            }), 404

        latitude = location["latitude"]
        longitude = location["longitude"]

        historical_url = (
            "https://archive-api.open-meteo.com/v1/archive"
        )

        historical_params = {
            "latitude": latitude,
            "longitude": longitude,
            "start_date": selected_date,
            "end_date": selected_date,
            "daily": (
                "weather_code,"
                "temperature_2m_max,"
                "temperature_2m_min,"
                "temperature_2m_mean,"
                "precipitation_sum,"
                "wind_speed_10m_max"
            ),
            "hourly": "relative_humidity_2m",
            "timezone": "auto"
        }

        response = requests.get(
            historical_url,
            params=historical_params,
            timeout=20
        )

        response.raise_for_status()

        data = response.json()

        daily = data.get("daily", {})
        hourly = data.get("hourly", {})

        humidity_values = [
            value for value in hourly.get(
                "relative_humidity_2m", []
            )
            if value is not None
        ]

        average_humidity = (
            round(sum(humidity_values) / len(humidity_values), 1)
            if humidity_values else None
        )

        result = {
            "city": location["name"],
            "country": location.get("country", ""),
            "date": selected_date,
            "temperature_max": daily.get(
                "temperature_2m_max", [None]
            )[0],
            "temperature_min": daily.get(
                "temperature_2m_min", [None]
            )[0],
            "temperature_mean": daily.get(
                "temperature_2m_mean", [None]
            )[0],
            "rainfall": daily.get(
                "precipitation_sum", [None]
            )[0],
            "wind_speed_max": daily.get(
                "wind_speed_10m_max", [None]
            )[0],
            "average_humidity": average_humidity,
            "weather_code": daily.get(
                "weather_code", [None]
            )[0]
        }

        return jsonify(result)

    except ValueError:
        return jsonify({
            "error": "Invalid date. Please use YYYY-MM-DD format."
        }), 400

    except requests.RequestException:
        return jsonify({
            "error": "Unable to retrieve historical weather data. The selected date may not be available yet."
        }), 503

    except (KeyError, IndexError, TypeError):
        return jsonify({
            "error": "Historical weather information is unavailable."
        }), 500


# ==========================================
# RUN FLASK APPLICATION
# ==========================================

if __name__ == "__main__":

    app.run(
        host="127.0.0.1",
        port=5000,
        debug=False
    )
