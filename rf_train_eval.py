import pandas as pd
import numpy as np

from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, confusion_matrix, classification_report
from sklearn.preprocessing import LabelEncoder
import joblib
import matplotlib.pyplot as plt


CSV_PATH = "FWFFM1_features.csv"   # change if you have more sequences later
MODEL_OUT = "rf_model.joblib"
PRED_OUT = "FWFFM1_predictions.csv"


def plot_confusion_matrix(cm, labels, title="Confusion Matrix", out_name="confusion_matrix.png"):
    plt.figure()
    plt.imshow(cm, interpolation="nearest")
    plt.title(title)
    plt.xticks(range(len(labels)), labels, rotation=30)
    plt.yticks(range(len(labels)), labels)

    # numbers inside cells
    thresh = cm.max() / 2 if cm.max() > 0 else 0.5
    for i in range(cm.shape[0]):
        for j in range(cm.shape[1]):
            plt.text(j, i, cm[i, j],
                     ha="center", va="center",
                     color="white" if cm[i, j] > thresh else "black")

    plt.ylabel("True Label")
    plt.xlabel("Predicted Label")
    plt.tight_layout()
    plt.savefig(out_name)
    plt.close()


def main():
    df = pd.read_csv(CSV_PATH)

    # --- Use only rows with valid labels
    # (Your stage column should be Normal/Abnormal/Fall)
    if "stage" not in df.columns:
        raise ValueError("CSV must include a 'stage' column (Normal/Abnormal/Fall).")

    # --- Feature columns (inputs)
    feature_cols = ["theta_deg", "WHR", "Gt", "sigmaG2_w10", "mean_conf"]

    missing = [c for c in feature_cols if c not in df.columns]
    if missing:
        raise ValueError(f"Missing feature columns in CSV: {missing}")

    # --- Clean (drop NaNs / inf)
    X = df[feature_cols].replace([np.inf, -np.inf], np.nan).dropna()
    y = df.loc[X.index, "stage"].astype(str)

    # Encode labels to 0..K-1
    le = LabelEncoder()
    y_enc = le.fit_transform(y)

    # Train/test split (stratified)
    X_train, X_test, y_train, y_test = train_test_split(
        X, y_enc,
        test_size=0.30,
        random_state=42,
        stratify=y_enc
    )

    # Random Forest (simple, stable defaults)
    clf = RandomForestClassifier(
        n_estimators=300,
        random_state=42,
        class_weight="balanced",
        max_depth=None
    )
    clf.fit(X_train, y_train)

    # Evaluate
    y_pred = clf.predict(X_test)
    acc = accuracy_score(y_test, y_pred)

    labels = le.classes_.tolist()
    cm = confusion_matrix(y_test, y_pred)

    print("\n=== Random Forest Results ===")
    print("Features used:", feature_cols)
    print(f"Accuracy: {acc:.4f}\n")
    print("Classification Report:")
    print(classification_report(y_test, y_pred, target_names=labels))

    print("Confusion Matrix (rows=true, cols=pred):")
    print(cm)

    # Save confusion matrix image
    plot_confusion_matrix(cm, labels, out_name="confusion_matrix.png")
    print("[OK] Saved confusion matrix plot: confusion_matrix.png")

    # Feature importance (optional plot)
    importances = clf.feature_importances_
    order = np.argsort(importances)[::-1]
    plt.figure()
    plt.bar([feature_cols[i] for i in order], importances[order])
    plt.title("Feature Importance (Random Forest)")
    plt.xticks(rotation=30, ha="right")
    plt.tight_layout()
    plt.savefig("feature_importance.png")
    plt.close()
    print("[OK] Saved feature importance plot: feature_importance.png")

    # Save model + label encoder
    joblib.dump({"model": clf, "label_encoder": le, "feature_cols": feature_cols}, MODEL_OUT)
    print(f"[OK] Saved model bundle: {MODEL_OUT}")

    # Save predictions for the full dataset
    df_pred = df.copy()
    df_pred = df_pred.replace([np.inf, -np.inf], np.nan).dropna(subset=feature_cols)
    full_pred = clf.predict(df_pred[feature_cols])
    df_pred["stage_pred"] = le.inverse_transform(full_pred)
    df_pred.to_csv(PRED_OUT, index=False)
    print(f"[OK] Saved predictions CSV: {PRED_OUT}")


if __name__ == "__main__":
    main()
