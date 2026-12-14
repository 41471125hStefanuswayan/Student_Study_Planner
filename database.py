import sqlite3
import os
import random
from datetime import datetime, timedelta


# ==================================
# DATABASE CONFIGURATION
# ==================================

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

DB_FOLDER = os.path.join(BASE_DIR, "database")
DB_PATH = os.path.join(DB_FOLDER, "study_planner.db")


# ==================================
# DATABASE CONNECTION
# ==================================

def connect_db():
    os.makedirs(DB_FOLDER, exist_ok=True)

    conn = sqlite3.connect(DB_PATH)

    return conn


# ==================================
# CREATE ACTIVE TASK TABLE
# ==================================

def create_table():
    conn = connect_db()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            subject TEXT NOT NULL,
            deadline TEXT NOT NULL,
            priority TEXT NOT NULL,
            status TEXT DEFAULT 'Pending'
        )
    """)

    conn.commit()
    conn.close()


# ==================================
# CREATE TASK HISTORY TABLE
# ==================================

def create_history_table():
    conn = connect_db()
    cursor = conn.cursor()

    # Create history table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS task_history (
            history_id INTEGER PRIMARY KEY AUTOINCREMENT,
            original_task_id INTEGER,
            name TEXT NOT NULL,
            subject TEXT NOT NULL,
            deadline TEXT NOT NULL,
            priority TEXT NOT NULL,
            original_status TEXT,
            action TEXT NOT NULL,
            action_date TEXT NOT NULL,
            xp_earned INTEGER DEFAULT 0
        )
    """)

    # Migration: add xp_earned to an existing history table
    cursor.execute("PRAGMA table_info(task_history)")
    columns = [column[1] for column in cursor.fetchall()]

    if "xp_earned" not in columns:
        cursor.execute("""
            ALTER TABLE task_history
            ADD COLUMN xp_earned INTEGER DEFAULT 0
        """)

    # Create player statistics table
    
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS player_stats (
            id INTEGER PRIMARY KEY,
            total_xp INTEGER NOT NULL DEFAULT 0,
            highest_level INTEGER NOT NULL DEFAULT 1
        )
    """)

    # Migration for existing player_stats table
    cursor.execute("PRAGMA table_info(player_stats)")
    player_columns = [
        column[1] for column in cursor.fetchall()
    ]

    if "highest_level" not in player_columns:
        cursor.execute("""
            ALTER TABLE player_stats
            ADD COLUMN highest_level INTEGER NOT NULL DEFAULT 1
        """)

    # Ensure the player record exists
    cursor.execute("""
        INSERT OR IGNORE INTO player_stats (id, total_xp)
        VALUES (1, 0)
    """)

    conn.commit()
    conn.close()


# ==================================
# ADD TASK
# ==================================

def add_task(name, subject, deadline, priority):
    conn = connect_db()
    cursor = conn.cursor()

    cursor.execute("""
        INSERT INTO tasks (name, subject, deadline, priority)
        VALUES (?, ?, ?, ?)
    """, (name, subject, deadline, priority))

    conn.commit()
    conn.close()


# ==================================
# CALCULATE TASK XP
# ==================================

def calculate_task_xp(deadline, completed_date=None):
    deadline_date = datetime.strptime(
        deadline, "%Y-%m-%d"
    ).date()

    if completed_date is None:
        completed_date = datetime.now().date()

    days_early = (deadline_date - completed_date).days

    # Completed late
    if days_early < 0:
        return 25

    # Completed on time or early
    base_xp = 50
    bonus_xp = min(days_early * 10, 30)

    return base_xp + bonus_xp


# ==================================
# GET ACTIVE TASKS
# ==================================

def get_tasks():
    conn = connect_db()
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM tasks")

    tasks = cursor.fetchall()

    conn.close()

    return tasks


# ==================================
# MOVE TASK TO HISTORY + AWARD XP
# ==================================

def move_task_to_history(task_id, action):
    conn = connect_db()
    cursor = conn.cursor()

    try:
        cursor.execute(
            "SELECT * FROM tasks WHERE id = ?",
            (task_id,)
        )

        task = cursor.fetchone()

        if task is None:
            conn.rollback()
            return False

        # Calculate XP only when the task is completed
        xp_earned = 0

        if str(action).strip().lower() == "completed":
            xp_earned = calculate_task_xp(task[3])

            # Add earned XP to player statistics
            cursor.execute("""
                UPDATE player_stats
                SET total_xp = total_xp + ?
                WHERE id = 1
            """, (xp_earned,))

        # Save task to history
        cursor.execute("""
            INSERT INTO task_history (
                original_task_id,
                name,
                subject,
                deadline,
                priority,
                original_status,
                action,
                action_date,
                xp_earned
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            task[0],
            task[1],
            task[2],
            task[3],
            task[4],
            task[5],
            action,
            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            xp_earned
        ))

        # Remove task from active tasks
        cursor.execute(
            "DELETE FROM tasks WHERE id = ?",
            (task_id,)
        )

        conn.commit()
        return True

    except sqlite3.Error:
        conn.rollback()
        raise

    finally:
        conn.close()


# ==================================
# GET TASK HISTORY
# ==================================

def get_task_history():
    conn = connect_db()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT * FROM task_history
        ORDER BY history_id DESC
    """)

    history = cursor.fetchall()

    conn.close()

    return history

# ==================================
# DASHBOARD STATISTICS
# ==================================

def get_dashboard_stats():

    # Get active tasks and task history
    tasks = get_tasks()
    history = get_task_history()

    # Count completed tasks from history
    completed = sum(
        1 for item in history
        if str(item[7]).strip().lower() == "completed"
    )

    # Count pending tasks
    pending = sum(
        1 for task in tasks
        if str(task[5]).strip().lower() == "pending"
    )

    # Count total tasks (excluding deleted tasks)
    total = len(tasks) + completed

    # Count overdue tasks
    today = datetime.today().date()
    overdue = 0

    for task in tasks:

        if str(task[5]).strip().lower() == "pending":

            deadline = datetime.strptime(
                task[3], "%Y-%m-%d"
            ).date()

            if deadline < today:
                overdue += 1

    # Calculate completion rate
    if total > 0:
        completion_rate = (completed / total) * 100
    else:
        completion_rate = 0

    return {
        "total": total,
        "completed": completed,
        "pending": pending,
        "overdue": overdue,
        "completion_rate": round(completion_rate, 1)
    }


# ==================================
# SUBJECT STATISTICS
# ==================================

def get_subject_stats():

    tasks = get_tasks()
    history = get_task_history()

    subject_stats = {}

    # Count active tasks by subject
    for task in tasks:

        subject = task[2]

        if subject not in subject_stats:
            subject_stats[subject] = 0

        subject_stats[subject] += 1

    # Count completed tasks by subject
    for item in history:

        if str(item[7]).strip().lower() == "completed":

            subject = item[3]

            if subject not in subject_stats:
                subject_stats[subject] = 0

            subject_stats[subject] += 1

    return subject_stats


# ==================================
# GET PLAYER STATS
# ==================================


def get_player_stats():
    conn = connect_db()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT total_xp, highest_level
        FROM player_stats
        WHERE id = 1
    """)

    result = cursor.fetchone()
    conn.close()

    if result is None:
        return {
            "total_xp": 0,
            "highest_level": 1
        }

    return {
        "total_xp": result[0],
        "highest_level": result[1]
    }


# ==================================
# UPDATE HIGHEST UNLOCKED LEVEL
# ==================================

def update_highest_level(level):
    conn = connect_db()
    cursor = conn.cursor()

    cursor.execute("""
        UPDATE player_stats
        SET highest_level = MAX(highest_level, ?)
        WHERE id = 1
    """, (level,))

    conn.commit()
    conn.close()

#test
def debug_xp():
    conn = connect_db()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT history_id, name, action, xp_earned
        FROM task_history
        ORDER BY history_id DESC
    """)

    print("\n===== XP HISTORY =====")
    for row in cursor.fetchall():
        print(row)

    cursor.execute("""
        SELECT * FROM player_stats
    """)

    print("\n===== PLAYER STATS =====")
    print(cursor.fetchall())

    conn.close()

# ==================================
# CHALLENGE SYSTEM CONFIGURATION
# ==================================

CHALLENGE_POOL = [
    {
        "title": "Study for 30 Minutes",
        "description": "Focus on studying for at least 30 minutes.",
        "difficulty": "Easy",
        "attack": 10
    },
    {
        "title": "Review Your Notes",
        "description": "Review notes from one of your classes.",
        "difficulty": "Easy",
        "attack": 10
    },
    {
        "title": "Read One Chapter",
        "description": "Read one chapter from a textbook.",
        "difficulty": "Normal",
        "attack": 20
    },
    {
        "title": "Practice Questions",
        "description": "Complete at least 10 practice questions.",
        "difficulty": "Normal",
        "attack": 20
    },
    {
        "title": "Study Mathematics",
        "description": "Practice mathematics for 45 minutes.",
        "difficulty": "Normal",
        "attack": 20
    },
    {
        "title": "Learn New Vocabulary",
        "description": "Learn and review 10 new vocabulary words.",
        "difficulty": "Easy",
        "attack": 10
    },
    {
        "title": "Complete an Assignment",
        "description": "Make meaningful progress on an assignment.",
        "difficulty": "Hard",
        "attack": 35
    },
    {
        "title": "Programming Practice",
        "description": "Practice coding for at least 60 minutes.",
        "difficulty": "Hard",
        "attack": 35
    },
    {
        "title": "Review Difficult Topics",
        "description": "Review one difficult topic from your course.",
        "difficulty": "Hard",
        "attack": 35
    },
    {
        "title": "Finish a Major Task",
        "description": "Complete one important academic task.",
        "difficulty": "Very Hard",
        "attack": 50
    },
    {
        "title": "Deep Study Session",
        "description": "Complete a focused 90-minute study session.",
        "difficulty": "Very Hard",
        "attack": 50
    },
    {
        "title": "Prepare for an Exam",
        "description": "Complete a focused exam preparation session.",
        "difficulty": "Very Hard",
        "attack": 50
    }
]


MONSTER_DATA = [
    {
        "name": "Slime Guardian",
        "max_hp": 300
    },
    {
        "name": "Goblin Warrior",
        "max_hp": 500
    },
    {
        "name": "Ancient Dragon",
        "max_hp": 1000
    }
]


# ==================================
# CREATE CHALLENGE TABLES
# ==================================

def create_challenge_tables():

    conn = connect_db()
    cursor = conn.cursor()

    # Daily challenge records
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS daily_challenges (
            challenge_id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_date TEXT NOT NULL,
            title TEXT NOT NULL,
            description TEXT NOT NULL,
            difficulty TEXT NOT NULL,
            attack_points INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'Pending',
            completed_at TEXT
        )
    """)

    # Daily settings and skip counter
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS challenge_daily_settings (
            challenge_date TEXT PRIMARY KEY,
            skip_used INTEGER NOT NULL DEFAULT 0
        )
    """)

    # Weekly monster records
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS weekly_monsters (
            monster_id INTEGER PRIMARY KEY AUTOINCREMENT,
            week_start TEXT NOT NULL,
            stage INTEGER NOT NULL,
            monster_name TEXT NOT NULL,
            max_hp INTEGER NOT NULL,
            current_hp INTEGER NOT NULL,
            defeated INTEGER NOT NULL DEFAULT 0,
            UNIQUE(week_start, stage)
        )
    """)

    # Challenge activity history
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS challenge_history (
            history_id INTEGER PRIMARY KEY AUTOINCREMENT,
            challenge_id INTEGER,
            title TEXT NOT NULL,
            action TEXT NOT NULL,
            attack_points INTEGER NOT NULL DEFAULT 0,
            action_date TEXT NOT NULL
        )
    """)

    # Monster rewards table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS monster_rewards (
            reward_id INTEGER PRIMARY KEY AUTOINCREMENT,
            monster_stage INTEGER UNIQUE,
            reward_name TEXT,
            reward_description TEXT,
            unlocked INTEGER DEFAULT 0,
            unlocked_at TEXT
        )
    """)

    # Insert default monster rewards
    rewards = [
        (
            1,
            "Slime Guardian Badge",
            "A badge awarded for defeating the Slime Guardian."
        ),
        (
            2,
            "Goblin Warrior Title",
            "An exclusive title awarded for defeating the Goblin Warrior."
        ),
        (
            3,
            "Dragon Slayer Trophy",
            "A prestigious trophy for defeating the Ancient Dragon."
        )
    ]

    cursor.executemany("""
        INSERT OR IGNORE INTO monster_rewards (
            monster_stage,
            reward_name,
            reward_description
        )
        VALUES (?, ?, ?)
    """, rewards)

    conn.commit()
    conn.close()


# ==================================
# GET CURRENT DATE AND WEEK
# ==================================

def get_challenge_today():

    return datetime.now().date()


def get_week_start():

    today = get_challenge_today()

    monday = today - timedelta(
        days=today.weekday()
    )

    return monday.strftime("%Y-%m-%d")


# ==================================
# INITIALIZE WEEKLY MONSTERS
# ==================================

def ensure_weekly_monsters():

    week_start = get_week_start()

    conn = connect_db()
    cursor = conn.cursor()

    for index, monster in enumerate(MONSTER_DATA, start=1):

        cursor.execute("""
            INSERT OR IGNORE INTO weekly_monsters (
                week_start,
                stage,
                monster_name,
                max_hp,
                current_hp,
                defeated
            )
            VALUES (?, ?, ?, ?, ?, 0)
        """, (
            week_start,
            index,
            monster["name"],
            monster["max_hp"],
            monster["max_hp"]
        ))

    conn.commit()
    conn.close()


# ==================================
# INITIALIZE DAILY CHALLENGES
# ==================================

def ensure_daily_challenges():

    today = get_challenge_today().strftime("%Y-%m-%d")

    # Make sure weekly monsters exist
    ensure_weekly_monsters()

    conn = connect_db()
    cursor = conn.cursor()

    try:

        cursor.execute("""
            INSERT OR IGNORE INTO challenge_daily_settings (
                challenge_date,
                skip_used
            )
            VALUES (?, 0)
        """, (today,))

        # Check whether today's initial challenges
        # have already been generated
        cursor.execute("""
            SELECT COUNT(*)
            FROM daily_challenges
            WHERE created_date = ?
        """, (today,))

        existing_count = cursor.fetchone()[0]

        if existing_count == 0:

            selected = random.sample(
                CHALLENGE_POOL,
                3
            )

            for challenge in selected:

                cursor.execute("""
                    INSERT INTO daily_challenges (
                        created_date,
                        title,
                        description,
                        difficulty,
                        attack_points,
                        status
                    )
                    VALUES (?, ?, ?, ?, ?, 'Pending')
                """, (
                    today,
                    challenge["title"],
                    challenge["description"],
                    challenge["difficulty"],
                    challenge["attack"]
                ))

        conn.commit()

    except sqlite3.Error:

        conn.rollback()
        raise

    finally:

        conn.close()


# ==================================
# GET DAILY CHALLENGES
# ==================================

def get_daily_challenges():

    ensure_daily_challenges()

    conn = connect_db()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT
            challenge_id,
            created_date,
            title,
            description,
            difficulty,
            attack_points,
            status,
            completed_at
        FROM daily_challenges
        WHERE status = 'Pending'
            OR (created_date = ? AND status = 'Completed')
        ORDER BY challenge_id DESC
     """, (get_challenge_today().strftime("%Y-%m-%d"),))

    challenges = cursor.fetchall()
    conn.close()

    return challenges


# ==================================
# GET DAILY SKIP COUNTER
# ==================================

def get_challenge_skip_count():

    today = get_challenge_today().strftime("%Y-%m-%d")

    ensure_daily_challenges()

    conn = connect_db()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT skip_used
        FROM challenge_daily_settings
        WHERE challenge_date = ?
    """, (today,))

    result = cursor.fetchone()

    conn.close()

    return result[0] if result else 0


# ==================================
# GET CURRENT WEEKLY MONSTER
# ==================================

def get_current_monster():

    ensure_weekly_monsters()

    week_start = get_week_start()

    conn = connect_db()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT
            monster_id,
            stage,
            monster_name,
            max_hp,
            current_hp,
            defeated
        FROM weekly_monsters
        WHERE week_start = ?
          AND defeated = 0
        ORDER BY stage ASC
        LIMIT 1
    """, (week_start,))

    monster = cursor.fetchone()

    conn.close()

    return monster


# ==================================
# GET ALL WEEKLY MONSTERS
# ==================================

def get_weekly_monsters():

    ensure_weekly_monsters()

    week_start = get_week_start()

    conn = connect_db()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT
            monster_id,
            stage,
            monster_name,
            max_hp,
            current_hp,
            defeated
        FROM weekly_monsters
        WHERE week_start = ?
        ORDER BY stage ASC
    """, (week_start,))

    monsters = cursor.fetchall()

    conn.close()

    return monsters


# ==================================
# SKIP DAILY CHALLENGE
# ==================================

def skip_daily_challenge(challenge_id):

    ensure_daily_challenges()

    today = get_challenge_today().strftime("%Y-%m-%d")

    conn = connect_db()
    cursor = conn.cursor()

    try:

        # Check skip allowance
        cursor.execute("""
            SELECT skip_used
            FROM challenge_daily_settings
            WHERE challenge_date = ?
        """, (today,))

        setting = cursor.fetchone()

        if setting is None or setting[0] >= 2:
            conn.rollback()
            return False

        # Find the challenge
        cursor.execute("""
            SELECT title, attack_points, status
            FROM daily_challenges
            WHERE challenge_id = ?
        """, (challenge_id,))

        old_challenge = cursor.fetchone()

        if old_challenge is None:
            conn.rollback()
            return False

        if old_challenge[2] != "Pending":
            conn.rollback()
            return False

        # Find unused replacement challenge
        cursor.execute("""
            SELECT title
            FROM daily_challenges
            WHERE created_date = ?
        """, (today,))

        used_titles = {
            row[0] for row in cursor.fetchall()
        }

        available = [
            item for item in CHALLENGE_POOL
            if item["title"] not in used_titles
        ]

        if not available:
            conn.rollback()
            return False

        replacement = random.choice(available)

        # Mark old challenge as skipped
        cursor.execute("""
            UPDATE daily_challenges
            SET status = 'Skipped'
            WHERE challenge_id = ?
        """, (challenge_id,))

        # Add replacement
        cursor.execute("""
            INSERT INTO daily_challenges (
                created_date,
                title,
                description,
                difficulty,
                attack_points,
                status
            )
            VALUES (?, ?, ?, ?, ?, 'Pending')
        """, (
            today,
            replacement["title"],
            replacement["description"],
            replacement["difficulty"],
            replacement["attack"]
        ))

        # Update skip counter
        cursor.execute("""
            UPDATE challenge_daily_settings
            SET skip_used = skip_used + 1
            WHERE challenge_date = ?
        """, (today,))

        # Record skip history
        cursor.execute("""
            INSERT INTO challenge_history (
                challenge_id,
                title,
                action,
                attack_points,
                action_date
            )
            VALUES (?, ?, 'Skipped', 0, ?)
        """, (
            challenge_id,
            old_challenge[0],
            datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        ))

        conn.commit()
        return True

    except sqlite3.Error:

        conn.rollback()
        raise

    finally:

        conn.close()


# ==================================
# COMPLETE DAILY CHALLENGE
# ==================================

def complete_daily_challenge(challenge_id):

    ensure_daily_challenges()

    week_start = get_week_start()

    conn = connect_db()
    cursor = conn.cursor()

    try:

        # Check challenge
        cursor.execute("""
            SELECT title, attack_points, status
            FROM daily_challenges
            WHERE challenge_id = ?
        """, (challenge_id,))

        challenge = cursor.fetchone()

        if challenge is None:
            conn.rollback()
            return False

        title, attack, status = challenge

        if status != "Pending":
            conn.rollback()
            return False

        # Get current monster
        cursor.execute("""
            SELECT stage, monster_name, current_hp
            FROM weekly_monsters
            WHERE week_start = ?
              AND defeated = 0
            ORDER BY stage ASC
            LIMIT 1
        """, (week_start,))

        monster = cursor.fetchone()

        # Mark challenge completed
        cursor.execute("""
            UPDATE daily_challenges
            SET status = 'Completed',
                completed_at = ?
            WHERE challenge_id = ?
        """, (
            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            challenge_id
        ))

        if monster is not None:

            stage, monster_name, current_hp = monster

            new_hp = max(0, current_hp - attack)

            defeated = 1 if new_hp == 0 else 0

            cursor.execute("""
                UPDATE weekly_monsters
                SET current_hp = ?,
                    defeated = ?
                WHERE week_start = ?
                  AND stage = ?
            """, (
                new_hp,
                defeated,
                week_start,
                stage
            ))

            # Unlock reward when monster is defeated
            if defeated == 1:

                cursor.execute("""
                    UPDATE monster_rewards
                    SET unlocked = 1,
                        unlocked_at = ?
                    WHERE monster_stage = ?
                """, (
                    datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    stage
                ))

        # Record completion
        cursor.execute("""
            INSERT INTO challenge_history (
                challenge_id,
                title,
                action,
                attack_points,
                action_date
            )
            VALUES (?, ?, 'Completed', ?, ?)
        """, (
            challenge_id,
            title,
            attack,
            datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        ))

        conn.commit()
        return True

    except sqlite3.Error:

        conn.rollback()
        raise

    finally:

        conn.close()


# ==================================
# GET CHALLENGE HISTORY
# ==================================

def get_challenge_history():

    conn = connect_db()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT *
        FROM challenge_history
        ORDER BY history_id DESC
    """)

    history = cursor.fetchall()

    conn.close()

    return history

def get_monster_rewards():
    conn = connect_db()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT
            reward_id,
            monster_stage,
            reward_name,
            reward_description,
            unlocked,
            unlocked_at
        FROM monster_rewards
        ORDER BY monster_stage
    """)

    rewards = cursor.fetchall()
    conn.close()

    return rewards


def unlock_monster_reward(monster_stage):
    conn = connect_db()
    cursor = conn.cursor()

    cursor.execute("""
        UPDATE monster_rewards
        SET unlocked = 1,
            unlocked_at = ?
        WHERE monster_stage = ?
    """, (
        datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        monster_stage
    ))

    conn.commit()
    conn.close()