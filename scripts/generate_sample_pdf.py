"""
generate_sample_pdf.py — Generate a sample study plan PDF for visual verification.

Usage:
    .venv\\Scripts\\python.exe scripts\\generate_sample_pdf.py

Outputs:
    artifacts/sample-study-plan.pdf
"""

import os
import sys

# Ensure project root is on the path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from trifstudx_agent.pdf_export import generate_study_plan_pdf

MOCK_PLAN = {
    "student_name": "Arjun Sharma",
    "topic": "Machine Learning Fundamentals",
    "generated_at": "2026-07-02T08:00:00",
    "session_id": "abcd1234-ef56-7890-ghij-klmnopqrstuv",
    "quiz_score_pct": 72,
    "correct_count": 9,
    "total_questions": 12,
    "question_results": [
        {"correct": True},
        {"correct": True},
        {"correct": False},
        {"correct": True},
        {"correct": True},
        {"correct": False},
        {"correct": True},
        {"correct": True},
        {"correct": True},
        {"correct": False},
        {"correct": True},
        {"correct": True},
    ],
    "weaknesses": [
        {"topic": "Gradient Descent Optimization",  "priority": "high"},
        {"topic": "Overfitting & Regularization",   "priority": "high"},
        {"topic": "Convolutional Neural Networks",  "priority": "medium"},
        {"topic": "Bias-Variance Tradeoff",         "priority": "medium"},
        {"topic": "Feature Engineering",            "priority": "low"},
    ],
    "days": [
        {
            "day": 1,
            "topic": "Linear Regression",
            "objective": "Understand the foundations of supervised learning by mastering linear regression, cost functions, and the normal equation.",
            "goal": "Implement linear regression from scratch and plot the cost curve.",
            "duration_minutes": 60,
            "difficulty": "easy",
            "resources": [
                {"title": "Andrew Ng's ML Specialization – Week 1", "url": "https://www.coursera.org/specializations/machine-learning-introduction"},
                {"title": "3Blue1Brown – Linear Algebra Essentials", "url": "https://www.youtube.com/watch?v=fNk_zzaMoSs"},
                {"title": "Scikit-Learn Linear Regression Docs",    "url": "https://scikit-learn.org/stable/modules/linear_model.html"},
            ],
        },
        {
            "day": 2,
            "topic": "Gradient Descent",
            "objective": "Implement and visualize batch, mini-batch, and stochastic gradient descent. Understand learning rate sensitivity.",
            "goal": "Tune learning rate and observe convergence on a toy dataset.",
            "duration_minutes": 75,
            "difficulty": "medium",
            "resources": [
                {"title": "CS229 Lecture Notes – Optimization", "url": "https://cs229.stanford.edu/notes2022fall/cs229-notes1.pdf"},
                {"title": "Karpathy: 'The spelled-out intro to neural networks'", "url": "https://www.youtube.com/watch?v=VMj-3S1tku0"},
            ],
        },
        {
            "day": 3,
            "topic": "Logistic Regression & Classification",
            "objective": "Extend regression to binary classification problems using the sigmoid function and cross-entropy loss.",
            "goal": "Build a logistic regression classifier on the Iris dataset and report accuracy.",
            "duration_minutes": 60,
            "difficulty": "medium",
            "resources": [
                {"title": "StatQuest – Logistic Regression",        "url": "https://www.youtube.com/watch?v=yIYKR4sgzI8"},
                {"title": "Kaggle – Titanic classification notebook", "url": "https://www.kaggle.com/competitions/titanic"},
                {"title": "Scikit-Learn LogisticRegression",        "url": "https://scikit-learn.org/stable/modules/generated/sklearn.linear_model.LogisticRegression.html"},
            ],
        },
        {
            "day": 4,
            "topic": "Neural Networks & Backpropagation",
            "objective": "Understand the multi-layer perceptron architecture and how gradients propagate backward through layers.",
            "goal": "Train a 2-layer MLP on MNIST and achieve >95% test accuracy.",
            "duration_minutes": 90,
            "difficulty": "hard",
            "resources": [
                {"title": "Michael Nielsen – Neural Networks and Deep Learning (Ch. 1–2)", "url": "http://neuralnetworksanddeeplearning.com/chap1.html"},
                {"title": "PyTorch quickstart tutorial", "url": "https://pytorch.org/tutorials/beginner/basics/quickstart_tutorial.html"},
            ],
        },
        {
            "day": 5,
            "topic": "Overfitting, Regularization & Validation",
            "objective": "Learn how to diagnose overfitting using learning curves and apply L1/L2 regularization and dropout.",
            "goal": "Compare regularized vs. unregularized models on a held-out validation set.",
            "duration_minutes": 60,
            "difficulty": "medium",
            "resources": [
                {"title": "Google ML Crash Course – Regularization", "url": "https://developers.google.com/machine-learning/crash-course/regularization-for-simplicity/l2-regularization"},
                {"title": "Dropout: A Simple Way to Prevent Neural Networks from Overfitting (paper)", "url": "https://jmlr.org/papers/v15/srivastava14a.html"},
            ],
        },
        {
            "day": 6,
            "topic": "Decision Trees & Ensemble Methods",
            "objective": "Explore tree-based models including Random Forests and Gradient Boosted Trees and understand their bias-variance profile.",
            "goal": "Train an XGBoost model on a Kaggle tabular dataset and interpret SHAP values.",
            "duration_minutes": 75,
            "difficulty": "medium",
            "resources": [
                {"title": "StatQuest – Random Forests", "url": "https://www.youtube.com/watch?v=J4Wdy0Wc_xQ"},
                {"title": "XGBoost documentation",      "url": "https://xgboost.readthedocs.io/en/stable/"},
                {"title": "SHAP explainability library", "url": "https://shap.readthedocs.io/en/latest/"},
            ],
        },
        {
            "day": 7,
            "topic": "Review, Reflection & Next Steps",
            "objective": "Consolidate all concepts, review your weakest topics, and build a personal roadmap for the next 30 days.",
            "goal": "Write a 1-page learning journal summarizing what you learned and what to study next.",
            "duration_minutes": 45,
            "difficulty": "easy",
            "resources": [
                {"title": "fast.ai Practical Deep Learning for Coders", "url": "https://course.fast.ai/"},
                {"title": "Kaggle Learn – Feature Engineering",          "url": "https://www.kaggle.com/learn/feature-engineering"},
            ],
        },
    ],
}


def main() -> None:
    out_dir = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "artifacts",
    )
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, "sample-study-plan.pdf")

    print("Generating sample study plan PDF…")
    pdf_bytes = generate_study_plan_pdf(MOCK_PLAN)

    with open(out_path, "wb") as f:
        f.write(pdf_bytes)

    print(f"✓  Written {len(pdf_bytes):,} bytes → {out_path}")


if __name__ == "__main__":
    main()
