from flask import Flask, request, jsonify
from flask_cors import CORS
import json
import os

print("Starting Flask application...")

app = Flask(__name__)
CORS(app)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_FILE = os.path.join(BASE_DIR, 'tasks.json')

def load_tasks():
    if not os.path.exists(DATA_FILE):
        with open(DATA_FILE, 'w') as f:
            json.dump([], f)
        return []
    try:
        with open(DATA_FILE, 'r') as f:
            return json.load(f)
    except json.JSONDecodeError:
        return []
    except PermissionError as e:
        app.logger.error(f"PermissionError: {e}")
        raise

def save_tasks(tasks):
    temporary_file = f"{DATA_FILE}.tmp"
    try:
        with open(temporary_file, 'w') as f:
            json.dump(tasks, f)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temporary_file, DATA_FILE)
    except OSError as e:
        app.logger.error(f"Could not save tasks: {e}")
        if os.path.exists(temporary_file):
            os.remove(temporary_file)
        raise

@app.route('/tasks', methods=['GET'])
def get_tasks():
    try:
        status = request.args.get('status')
        tasks = load_tasks()
        if status:
            tasks = [task for task in tasks if task['status'] == status]
        return jsonify(tasks)
    except Exception as e:
        app.logger.error(f"Error getting tasks: {e}")
        return jsonify({'error': 'Internal Server Error'}), 500

@app.route('/tasks', methods=['POST'])
def add_task():
    try:
        new_task = request.get_json(silent=True)
        if not isinstance(new_task, dict):
            return jsonify({'error': 'Request body must be a JSON object'}), 400

        task_id = new_task.get('id')
        text = new_task.get('text')
        status = new_task.get('status')
        if (
            type(task_id) is not int
            or not isinstance(text, str)
            or not text.strip()
            or status not in {'complete', 'incomplete'}
        ):
            return jsonify({'error': 'Invalid task data'}), 400

        tasks = load_tasks()
        if any(task.get('id') == task_id for task in tasks):
            return jsonify({'error': 'Task ID already exists'}), 409

        validated_task = {
            'id': task_id,
            'text': text.strip(),
            'status': status,
        }
        tasks.append(validated_task)
        save_tasks(tasks)
        return jsonify(validated_task), 201
    except PermissionError:
        return jsonify({'error': 'Permission denied'}), 500
    except Exception as e:
        app.logger.error(f"Error adding task: {e}")
        return jsonify({'error': 'Internal Server Error'}), 500

@app.route('/tasks/<int:task_id>', methods=['PUT'])
def update_task(task_id):
    try:
        updates = request.get_json(silent=True)
        if not isinstance(updates, dict):
            return jsonify({'error': 'Request body must be a JSON object'}), 400

        if set(updates) - {'id', 'text', 'status'}:
            return jsonify({'error': 'Unsupported task fields'}), 400
        if 'id' in updates and (
            type(updates['id']) is not int or updates['id'] != task_id
        ):
            return jsonify({'error': 'Task ID cannot be changed'}), 400

        validated_updates = {}
        if 'text' in updates:
            if not isinstance(updates['text'], str) or not updates['text'].strip():
                return jsonify({'error': 'Task text cannot be empty'}), 400
            validated_updates['text'] = updates['text'].strip()
        if 'status' in updates:
            if updates['status'] not in {'complete', 'incomplete'}:
                return jsonify({'error': 'Invalid task status'}), 400
            validated_updates['status'] = updates['status']
        if not validated_updates:
            return jsonify({'error': 'No task changes provided'}), 400

        tasks = load_tasks()
        task = next((task for task in tasks if task['id'] == task_id), None)
        if not task:
            return jsonify({'error': 'Task not found'}), 404

        task.update(validated_updates)
        save_tasks(tasks)
        return jsonify(task)
    except Exception as e:
        app.logger.error(f"Error updating task: {e}")
        return jsonify({'error': 'Internal Server Error'}), 500

@app.route('/tasks/<int:task_id>', methods=['DELETE'])
def delete_task(task_id):
    try:
        tasks = load_tasks()
        tasks = [task for task in tasks if task['id'] != task_id]
        save_tasks(tasks)
        return '', 204
    except Exception as e:
        app.logger.error(f"Error deleting task: {e}")
        return jsonify({'error': 'Internal Server Error'}), 500

if __name__ == '__main__':
    print("Running Flask app...")
    app.run(debug=True)