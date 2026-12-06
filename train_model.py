import pandas as pd
from sklearn.ensemble import RandomForestClassifier
import joblib

# Load dataset
data = pd.read_csv("dataset.csv")

# Select input features
X = data[
    [
        "rainfall",
        "temperature",
        "slope_angle",
        "soil_moisture",
        "vibration"
    ]
]

# Select target
y = data["risk"]

# Create Random Forest model
model = RandomForestClassifier(
    n_estimators=100,
    random_state=42
)

# Train the model
model.fit(X, y)

# Save trained model
joblib.dump(model, "rockfall_model.pkl")

print("================================")
print("AI MODEL TRAINED SUCCESSFULLY")
print("================================")
print("Model saved as rockfall_model.pkl")
