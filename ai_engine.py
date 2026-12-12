
import pandas as pd
from sklearn.tree import DecisionTreeClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score


# Demo training data
# Difficulty: 1 = Easy, 2 = Medium, 3 = Hard
def create_training_data():
    records = []

    for accuracy in [20, 35, 45, 55, 65, 75, 85, 95]:
        for current_level in [1, 2, 3]:
            for response_time in [5, 20, 40]:

                if accuracy >= 80 and response_time <= 20:
                    recommended = min(current_level + 1, 3)

                elif accuracy < 50 or response_time > 30:
                    recommended = max(current_level - 1, 1)

                else:
                    recommended = current_level

                records.append({
                    "accuracy": accuracy,
                    "current_difficulty": current_level,
                    "response_time": response_time,
                    "recommended_difficulty": recommended
                })

    return pd.DataFrame(records)


# Train the machine-learning model
training_data = create_training_data()

X = training_data[
    ["accuracy", "current_difficulty", "response_time"]
]

y = training_data["recommended_difficulty"]

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.2,
    random_state=42
)

model = DecisionTreeClassifier(random_state=42)
model.fit(X_train, y_train)

# Check model performance on the test split
predictions = model.predict(X_test)
model_accuracy = accuracy_score(y_test, predictions)


def recommend_difficulty(
    accuracy,
    current_difficulty=1,
    response_time=10
):
    """Predict the next difficulty level using the trained model."""

    features = pd.DataFrame([{
        "accuracy": accuracy,
        "current_difficulty": current_difficulty,
        "response_time": response_time
    }])

    prediction = model.predict(features)

    return int(prediction[0])


def get_difficulty_name(level):
    """Convert a difficulty number into a readable name."""

    difficulty_names = {
        1: "Easy",
        2: "Medium",
        3: "Hard"
    }

    return difficulty_names.get(level, "Easy")
