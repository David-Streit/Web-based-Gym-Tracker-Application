"""Common exercises available to every user (built-in catalog).

(name, muscle group name). The muscle group is used for the weekly heatmap.
"""

DEFAULT_EXERCISES: list[tuple[str, str]] = [
    # Chest
    ("Barbell Bench Press", "Chest"),
    ("Incline Barbell Bench Press", "Chest"),
    ("Dumbbell Bench Press", "Chest"),
    ("Incline Dumbbell Press", "Chest"),
    ("Chest Press Machine", "Chest"),
    ("Cable Fly", "Chest"),
    ("Pec Deck", "Chest"),
    ("Push-up", "Chest"),
    ("Dips", "Chest"),
    # Back
    ("Deadlift", "Back"),
    ("Pull-up", "Back"),
    ("Chin-up", "Back"),
    ("Lat Pulldown", "Back"),
    ("Barbell Row", "Back"),
    ("Dumbbell Row", "Back"),
    ("Seated Cable Row", "Back"),
    ("T-Bar Row", "Back"),
    ("Back Extension", "Back"),
    # Shoulders
    ("Overhead Press", "Shoulders"),
    ("Seated Dumbbell Shoulder Press", "Shoulders"),
    ("Arnold Press", "Shoulders"),
    ("Lateral Raise", "Shoulders"),
    ("Front Raise", "Shoulders"),
    ("Reverse Fly", "Shoulders"),
    ("Face Pull", "Shoulders"),
    ("Shrugs", "Shoulders"),
    # Biceps
    ("Barbell Curl", "Biceps"),
    ("Dumbbell Curl", "Biceps"),
    ("Hammer Curl", "Biceps"),
    ("Preacher Curl", "Biceps"),
    ("Cable Curl", "Biceps"),
    ("Concentration Curl", "Biceps"),
    # Triceps
    ("Triceps Pushdown", "Triceps"),
    ("Overhead Triceps Extension", "Triceps"),
    ("Skull Crusher", "Triceps"),
    ("Close-Grip Bench Press", "Triceps"),
    ("Triceps Kickback", "Triceps"),
    # Legs
    ("Back Squat", "Legs"),
    ("Front Squat", "Legs"),
    ("Leg Press", "Legs"),
    ("Romanian Deadlift", "Legs"),
    ("Walking Lunge", "Legs"),
    ("Bulgarian Split Squat", "Legs"),
    ("Hack Squat", "Legs"),
    ("Leg Extension", "Legs"),
    ("Lying Leg Curl", "Legs"),
    ("Hip Thrust", "Legs"),
    ("Standing Calf Raise", "Legs"),
    ("Seated Calf Raise", "Legs"),
    # Abs
    ("Crunch", "Abs"),
    ("Plank", "Abs"),
    ("Hanging Leg Raise", "Abs"),
    ("Cable Crunch", "Abs"),
    ("Russian Twist", "Abs"),
    ("Ab Wheel Rollout", "Abs"),
]
