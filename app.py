from flask import Flask, render_template, request, jsonify
import pandas as pd
import joblib
import urllib.request
import urllib.parse
import json

app = Flask(__name__)


# =========================================================
# LOAD AI MODEL
# =========================================================

MODEL_FILE = "rockfall_model.pkl"

try:

    model = joblib.load(MODEL_FILE)

    print("AI model loaded successfully.")

except Exception as e:

    print("ERROR loading AI model:")
    print(e)

    model = None


# =========================================================
# OPTIONAL MINE DATA
# =========================================================
# Used only for prototype slope and vibration values.
# Real mine sensors can replace these later.
# =========================================================

LOCATION_FILE = "location_data.csv"

try:

    location_data = pd.read_csv(
        LOCATION_FILE
    )

    location_data["location"] = (
        location_data["location"]
        .astype(str)
        .str.strip()
        .str.lower()
    )

    print("Location prototype data loaded.")

except Exception:

    location_data = pd.DataFrame()

    print(
        "location_data.csv not available."
    )


# =========================================================
# HOME
# =========================================================

@app.route("/")
def home():

    return render_template(
        "index.html"
    )


# =========================================================
# OPEN-METEO HELPER
# =========================================================

def get_json_from_url(url):

    try:

        request = urllib.request.Request(

            url,

            headers={
                "User-Agent":
                "MineGuard-AI-College-Project"
            }

        )

        with urllib.request.urlopen(
            request,
            timeout=15
        ) as response:

            data = response.read()

            return json.loads(
                data.decode("utf-8")
            )

    except Exception as e:

        print(
            "API request error:",
            e
        )

        return None


# =========================================================
# LOCATION GEOCODING
# =========================================================

def find_location(location):

    encoded_location = urllib.parse.quote(
        location
    )

    url = (
        "https://geocoding-api.open-meteo.com/v1/search"
        "?name="
        + encoded_location
        + "&count=1"
        + "&language=en"
        + "&format=json"
    )

    data = get_json_from_url(
        url
    )

    if not data:

        return None

    results = data.get(
        "results",
        []
    )

    if not results:

        return None

    return results[0]


# =========================================================
# CURRENT ENVIRONMENTAL DATA
# =========================================================

def get_environmental_data(
    latitude,
    longitude
):

    url = (

        "https://api.open-meteo.com/v1/forecast"

        "?latitude="
        + str(latitude)

        + "&longitude="
        + str(longitude)

        + "&current="
        + "temperature_2m,"
        + "relative_humidity_2m,"
        + "precipitation,"
        + "rain,"
        + "wind_speed_10m"

        + "&hourly="
        + "temperature_2m,"
        + "relative_humidity_2m,"
        + "precipitation,"
        + "rain,"
        + "soil_moisture_0_to_1cm"

        + "&forecast_days=1"

        + "&timezone=auto"

    )


    data = get_json_from_url(
        url
    )


    if not data:

        return None


    current = data.get(
        "current",
        {}
    )


    hourly = data.get(
        "hourly",
        {}
    )


    # =====================================================
    # FIND CURRENT HOUR
    # =====================================================

    current_time = current.get(
        "time"
    )


    times = hourly.get(
        "time",
        []
    )


    current_index = 0


    if current_time in times:

        current_index = times.index(
            current_time
        )


    # =====================================================
    # SOIL MOISTURE
    # =====================================================

    soil_values = hourly.get(
        "soil_moisture_0_to_1cm",
        []
    )


    soil_moisture = 0


    if (
        soil_values
        and current_index < len(soil_values)
    ):

        soil_value = soil_values[
            current_index
        ]

        if soil_value is not None:

            # Convert m³/m³ to approximate %
            soil_moisture = (
                float(soil_value)
                * 100
            )


    return {

        "temperature":
            float(
                current.get(
                    "temperature_2m",
                    0
                )
            ),

        "humidity":
            float(
                current.get(
                    "relative_humidity_2m",
                    0
                )
            ),

        "precipitation":
            float(
                current.get(
                    "precipitation",
                    0
                )
            ),

        "rain":
            float(
                current.get(
                    "rain",
                    0
                )
            ),

        "wind_speed":
            float(
                current.get(
                    "wind_speed_10m",
                    0
                )
            ),

        "soil_moisture":
            round(
                soil_moisture,
                2
            ),

        "time":
            current_time

    }


# =========================================================
# GET PROTOTYPE MINE PARAMETERS
# =========================================================

def get_mine_parameters(
    location
):

    slope_angle = 45.0

    vibration = 3.0

    if not location_data.empty:

        result = location_data[
            location_data["location"]
            == location.lower()
        ]

        if result.empty:

            result = location_data[
                location_data["location"]
                .str.contains(
                    location.lower(),
                    case=False,
                    na=False
                )
            ]


        if not result.empty:

            row = result.iloc[0]

            if "slope_angle" in row:

                slope_angle = float(
                    row["slope_angle"]
                )


            if "vibration" in row:

                vibration = float(
                    row["vibration"]
                )


    return {

        "slope_angle":
            slope_angle,

        "vibration":
            vibration

    }


# =========================================================
# AUTOMATIC LOCATION + LIVE DATA + AI
# =========================================================

@app.route(
    "/location-data",
    methods=["POST"]
)
def location_data_api():

    try:

        request_data = request.get_json()

        location = str(
            request_data.get(
                "location",
                ""
            )
        ).strip()


        if not location:

            return jsonify({

                "success": False,

                "message":
                "Please enter a location."

            })


        print(
            "Searching:",
            location
        )


        # =================================================
        # FIND LOCATION
        # =================================================

        place = find_location(
            location
        )


        if not place:

            return jsonify({

                "success": False,

                "message":
                "Location not found."

            })


        latitude = float(
            place["latitude"]
        )

        longitude = float(
            place["longitude"]
        )


        display_location = (
            place.get(
                "name",
                location
            )
            + ", "
            + place.get(
                "admin1",
                ""
            )
            + ", "
            + place.get(
                "country",
                ""
            )
        )


        # =================================================
        # GET LIVE ENVIRONMENT
        # =================================================

        environment = (
            get_environmental_data(
                latitude,
                longitude
            )
        )


        if environment is None:

            return jsonify({

                "success": False,

                "message":
                "Unable to get live environmental data."

            })


        # =================================================
        # MINE PARAMETERS
        # =================================================

        mine_parameters = (
            get_mine_parameters(
                location
            )
        )


        slope_angle = (
            mine_parameters[
                "slope_angle"
            ]
        )


        vibration = (
            mine_parameters[
                "vibration"
            ]
        )


        # =================================================
        # LIVE SENSOR VALUES
        # =================================================

        rainfall = (
            environment["rain"]
        )


        temperature = (
            environment["temperature"]
        )


        soil_moisture = (
            environment["soil_moisture"]
        )


        # =================================================
        # AI PREDICTION
        # =================================================

        if model is None:

            return jsonify({

                "success": False,

                "message":
                "AI model is not loaded."

            })


        input_data = pd.DataFrame(

            [[

                rainfall,

                temperature,

                slope_angle,

                soil_moisture,

                vibration

            ]],

            columns=[

                "rainfall",

                "temperature",

                "slope_angle",

                "soil_moisture",

                "vibration"

            ]

        )


        prediction = model.predict(
            input_data
        )[0]


        risk = str(
            prediction
        ).strip()


        # =================================================
        # CONVERT NUMERIC LABEL
        # =================================================

        if risk == "0":

            risk = "Low"

        elif risk == "1":

            risk = "Medium"

        elif risk == "2":

            risk = "High"


        risk_lower = risk.lower()


        if risk_lower in [
            "low",
            "low risk"
        ]:

            risk = "Low"


        elif risk_lower in [
            "medium",
            "medium risk",
            "moderate"
        ]:

            risk = "Medium"


        elif risk_lower in [
            "high",
            "high risk"
        ]:

            risk = "High"


        # =================================================
        # CONFIDENCE
        # =================================================

        confidence = 0


        if hasattr(
            model,
            "predict_proba"
        ):

            probabilities = (
                model.predict_proba(
                    input_data
                )[0]
            )


            confidence = round(

                float(
                    max(probabilities)
                ) * 100,

                2

            )


        # =================================================
        # RESPONSE
        # =================================================

        return jsonify({

            "success": True,

            "location":
                display_location,

            "latitude":
                latitude,

            "longitude":
                longitude,

            # LIVE DATA

            "rainfall":
                round(
                    rainfall,
                    2
                ),

            "temperature":
                round(
                    temperature,
                    2
                ),

            "soil_moisture":
                round(
                    soil_moisture,
                    2
                ),

            "humidity":
                round(
                    environment["humidity"],
                    2
                ),

            "wind_speed":
                round(
                    environment["wind_speed"],
                    2
                ),

            "precipitation":
                round(
                    environment["precipitation"],
                    2
                ),

            "data_time":
                environment["time"],

            # PROTOTYPE MINE DATA

            "slope_angle":
                slope_angle,

            "vibration":
                vibration,

            # AI

            "risk":
                risk,

            "confidence":
                confidence

        })


    except Exception as e:

        print(
            "Location API error:",
            e
        )


        return jsonify({

            "success": False,

            "message":
                str(e)

        }), 500


# =========================================================
# MANUAL PREDICTION
# =========================================================

@app.route(
    "/predict",
    methods=["POST"]
)
def predict():

    try:

        data = request.get_json()


        rainfall = float(
            data["rainfall"]
        )

        temperature = float(
            data["temperature"]
        )

        slope_angle = float(
            data["slope_angle"]
        )

        soil_moisture = float(
            data["soil_moisture"]
        )

        vibration = float(
            data["vibration"]
        )


        if model is None:

            return jsonify({

                "error":
                "AI model is not loaded."

            }), 500


        input_data = pd.DataFrame(

            [[

                rainfall,

                temperature,

                slope_angle,

                soil_moisture,

                vibration

            ]],

            columns=[

                "rainfall",

                "temperature",

                "slope_angle",

                "soil_moisture",

                "vibration"

            ]

        )


        prediction = model.predict(
            input_data
        )[0]


        risk = str(
            prediction
        ).strip()


        if risk == "0":

            risk = "Low"

        elif risk == "1":

            risk = "Medium"

        elif risk == "2":

            risk = "High"


        confidence = 0


        if hasattr(
            model,
            "predict_proba"
        ):

            probabilities = (
                model.predict_proba(
                    input_data
                )[0]
            )


            confidence = round(

                float(
                    max(probabilities)
                ) * 100,

                2

            )


        return jsonify({

            "risk":
                risk,

            "confidence":
                confidence

        })


    except Exception as e:

        return jsonify({

            "error":
                str(e)

        }), 500


# =========================================================
# RUN
# =========================================================

if __name__ == "__main__":

    print("")
    print(
        "=========================================="
    )
    print(
        "       MINEGUARD AI ROCKFALL SYSTEM"
    )
    print(
        "=========================================="
    )
    print("")
    print(
        "🌍 Live environmental data: ON"
    )
    print(
        "🤖 AI model: ON"
    )
    print("")

    app.run(
        debug=True
    )