# env\Scripts\activate.bat
# uvicorn main:app -–reload

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
import google.oauth2.id_token
from google.auth.transport import requests
from google.cloud import firestore
from google.cloud.firestore_v1.base_query import FieldFilter
from typing import Union
import starlette.status as status
import datetime

app = FastAPI()
firestore_db = firestore.Client()
firebase_request_adapter = requests.Request()

app.mount('/static', StaticFiles(directory='static'), name="static")
templates = Jinja2Templates(directory='templates')

def format_datetime(value, format='%Y-%m-%d %H:%M:%S'):
    if isinstance(value, str):
        value = datetime.fromisoformat(value)
    return value.strftime(format)

templates.env.filters['format_datetime'] = format_datetime

def getUser(user_token):
    user = firestore_db.collection('users').document(user_token['user_id'])
    if not user.get().exists:
        user_data = {
            'name': user_token['email'],
        }
        firestore_db.collection('users').document(user_token['user_id']).set(user_data)
    return user

def validateFirebaseToken(id_token):
    if not id_token:
        return None

    user_token = None
    try:
        user_token = google.oauth2.id_token.verify_firebase_token(id_token, firebase_request_adapter)
    except ValueError as err:
        print(str(err))

    return user_token

@app.get("/", response_class=HTMLResponse)
async def root(request: Request):
    id_token = request.cookies.get("token")
    user_token = validateFirebaseToken(id_token)
    if not user_token:
        return RedirectResponse('/login')
    user = getUser(user_token).get()
    error_message = None
    query_params = request.query_params
    error_code = query_params.get("error_code", '')
    print(error_code)

    if error_code == 101 or error_code == '101':
        error_message = 'This board contains task(s), unable to delete'
    if error_code == 102 or error_code == '102':
        error_message = 'This board contains user(s), unable to delete'
    boards = list(firestore_db.collection('boards').where('createdBy', '==', user_token['user_id']).stream())
    joined_boards = list(firestore_db.collection('boards').where('users', 'array_contains', user_token['user_id']).stream())
    return templates.TemplateResponse('main.html', { 'request': request, 'user_token': user_token, 'error_message': error_message, 'boards_list': boards + joined_boards })

@app.get("/login", response_class=HTMLResponse)
async def login(request: Request):
    id_token = request.cookies.get("token")
    user_token = validateFirebaseToken(id_token)
    if user_token:
        return RedirectResponse('/')
    
    return templates.TemplateResponse('login.html', {'request': request, 'error_message': None})

@app.get("/board/{board_id}", response_class=HTMLResponse)
async def boardDetail(request: Request, board_id: str):
    id_token = request.cookies.get("token")
    user_token = validateFirebaseToken(id_token)
    if not user_token:
        return RedirectResponse('/login')
    if not board_id:
        return RedirectResponse('/')
    board = firestore_db.collection('boards').document(board_id)
    if not board.get().exists:
        return RedirectResponse('/', status_code=status.HTTP_302_FOUND)
    activeTasks = list(firestore_db.collection('tasks').where('board_id', '==', board_id).where('finished', 'in', [False, None]).stream())
    completeTasks = list(firestore_db.collection('tasks').where('board_id', '==', board_id).where('finished', '==', True).stream())
    
    board_data = board.get().to_dict()
    user_ids = board_data.get('users', []) 
    doc_refs = [firestore_db.collection('users').document(uid) for uid in user_ids]
    users = list(firestore_db.get_all(doc_refs))
    creator = []
    creator_doc = firestore_db.collection('users').document(board_data.get('createdBy')).get()
    if creator_doc.exists:
        creator.append(creator_doc)
    return templates.TemplateResponse('board-detail.html', {'request': request, 'user_token': user_token, 'error_message': None, 'board': board.get(), 'active_tasks': activeTasks, 'complete_tasks': completeTasks, 'users': creator + users})

@app.get("/add-board", response_class=HTMLResponse)
async def addBoard(request: Request):
    id_token = request.cookies.get("token")

    user_token = validateFirebaseToken(id_token)
    if not user_token:
        return RedirectResponse('/login')

    return templates.TemplateResponse('board.html', {'request': request, 'user_token': user_token, 'error_message': None, 'board': None, 'board_id': None})

@app.post("/add-board", response_class=RedirectResponse)
async def addBoardPost(request: Request):
    id_token = request.cookies.get("token")
    user_token = validateFirebaseToken(id_token)
    if not user_token:
        return RedirectResponse('/login')
    
    form = await request.form()
    board = list(firestore_db.collection('boards').where('name', '==', form['name']).stream())
    if board:
        return templates.TemplateResponse('board.html', {'request': request, 'user_token': user_token, 'error_message': 'Board name already exists', 'board_id': None, 'board': form })
    board_ref = firestore_db.collection('boards').document()
    board_ref.set({
        'name': form['name'],
        'createdBy': user_token['user_id'],
        'users': []
    })
    
    return RedirectResponse('/', status_code=status.HTTP_302_FOUND)

@app.get("/update-board/{board_id}", response_class=HTMLResponse)
async def updateBoard(request: Request, board_id: str):
    id_token = request.cookies.get("token")
    user_token = validateFirebaseToken(id_token)
    if not user_token:
        return RedirectResponse('/login')
    if not board_id:
        return RedirectResponse('/')
    board = firestore_db.collection('boards').document(board_id)
    if not board.get().exists:
        return RedirectResponse('/', status_code=status.HTTP_302_FOUND)
    return templates.TemplateResponse('board.html', {'request': request, 'user_token': user_token, 'error_message': None, 'board': board.get(), 'board_id': board_id})

@app.post("/update-board/{board_id}", response_class=RedirectResponse)    
async def updateBoardPost(request: Request, board_id: str):
    id_token = request.cookies.get("token")
    user_token = validateFirebaseToken(id_token)
    if not user_token:
        return RedirectResponse('/login')
    if not board_id:
        return RedirectResponse('/')
    
    form = await request.form()
    board_ref = firestore_db.collection('boards').document(board_id)
    if not board_ref.get().exists:
        return RedirectResponse('/', status_code=status.HTTP_302_FOUND)
    board = list(firestore_db.collection('boards').where('name', '==', form['name']).stream())
    if board and board[0].id != board_id:
        return templates.TemplateResponse('board.html', {'request': request, 'user_token': user_token, 'error_message': 'Board name already exists', 'board_id': board_id, 'board': form })
    board_ref.update({
        'name': form['name']
    })
    return RedirectResponse('/', status_code=status.HTTP_302_FOUND)

@app.post("/delete-board/{board_id}", response_class=RedirectResponse)
async def deleteBoard(request: Request, board_id: str):
    id_token = request.cookies.get("token")
    user_token = validateFirebaseToken(id_token)
    if not user_token:
        return RedirectResponse('/login')
    if not board_id:
        return RedirectResponse('/')
    
    board_ref = firestore_db.collection('boards').document(board_id)
    if not board_ref.get().exists:
        return RedirectResponse('/', status_code=status.HTTP_302_FOUND)
    board_data = board_ref.get().to_dict()
    if board_data.get('users'):
        return RedirectResponse('/?error_code=102', status_code=status.HTTP_302_FOUND)
    tasks = list(firestore_db.collection('tasks').where('board_id', '==', board_id).stream())
    if tasks:
        return RedirectResponse('/?error_code=101', status_code=status.HTTP_302_FOUND)
    board_ref.delete()
    
    return RedirectResponse('/', status_code=status.HTTP_302_FOUND)

@app.get("/add-task/{board_id}", response_class=HTMLResponse)
async def addTask(request: Request, board_id: str):
    id_token = request.cookies.get("token")
    user_token = validateFirebaseToken(id_token)
    if not user_token:
        return RedirectResponse('/login')
    if not board_id:
        return RedirectResponse('/')
    board = firestore_db.collection('boards').document(board_id)
    if not board.get().exists:
        return RedirectResponse('/', status_code=status.HTTP_302_FOUND)
    board_data = board.get().to_dict()
    creator = []
    creator_doc = firestore_db.collection('users').document(board_data.get('createdBy')).get()
    if creator_doc.exists:
        creator.append(creator_doc)
    user_ids = board_data.get('users', [])
    doc_refs = [firestore_db.collection('users').document(uid) for uid in user_ids]
    users = list(firestore_db.get_all(doc_refs))
    return templates.TemplateResponse('task.html', { 'request': request, 'user_token': user_token, 'error_message': None, 'board_id': board_id, 'task': None, 'task_id': None, 'users_list': creator + users})

@app.post("/add-task/{board_id}", response_class=RedirectResponse)
async def addTaskPost(request: Request, board_id: str):
    id_token = request.cookies.get("token")
    user_token = validateFirebaseToken(id_token)
    if not user_token:
        return RedirectResponse('/login')
    form = await request.form()
    if not board_id:
        return RedirectResponse('/')
    task = list(firestore_db.collection('tasks').where('name', '==', form['name']).stream())
    if task:
        return templates.TemplateResponse('task.html', {'request': request, 'user_token': user_token, 'error_message': 'Task name already exists', 'board_id': board_id, 'task': form, 'task_id': None })
    task_ref = firestore_db.collection('tasks').document()
    task_ref.set({
        'name': form['name'],
        'dueDate': form['dueDate'],
        'board_id': board_id,
        'finished': False,
        'executors': form.getlist('executors'),
        'completeTime': None
    })
    return RedirectResponse('/board/{}'.format(board_id), status_code=status.HTTP_302_FOUND)

@app.post("/updateCompletion/{task_id}", response_class=RedirectResponse)
async def updateCompletion(request: Request, task_id: str):
    id_token = request.cookies.get("token")
    user_token = validateFirebaseToken(id_token)
    form = await request.form()
    if not form['board_id']:
        return RedirectResponse('/')
    if not user_token:
        return RedirectResponse('/login')
    if not task_id:
        return RedirectResponse('/')
    task_ref = firestore_db.collection('tasks').document(task_id)
    if not task_ref.get().exists:
        return RedirectResponse('/', status_code=status.HTTP_302_FOUND)
    finished_value = task_ref.get().to_dict().get('finished', False)
    task_ref.update({
        'finished': False if finished_value else True,
        'completeTime': datetime.datetime.now()
    })
    return RedirectResponse('/board/{}'.format(form['board_id']), status_code=status.HTTP_302_FOUND)

@app.get("/update-task/{board_id}/{task_id}", response_class=HTMLResponse)
async def updateTask(request: Request, board_id: str, task_id: str):
    id_token = request.cookies.get("token")
    user_token = validateFirebaseToken(id_token)
    if not user_token:
        return RedirectResponse('/login')
    if not task_id:
        return RedirectResponse('/')
    if not board_id:
        return RedirectResponse('/')
    task_ref = firestore_db.collection('tasks').document(task_id)
    if not task_ref.get().exists:
        return RedirectResponse('/', status_code=status.HTTP_302_FOUND)
    board = firestore_db.collection('boards').document(board_id)
    if not board.get().exists:
        return RedirectResponse('/', status_code=status.HTTP_302_FOUND)
    board_data = board.get().to_dict()
    creator = []
    creator_doc = firestore_db.collection('users').document(board_data.get('createdBy')).get()
    if creator_doc.exists:
        creator.append(creator_doc)
    user_ids = board_data.get('users', [])
    doc_refs = [firestore_db.collection('users').document(uid) for uid in user_ids]
    users = list(firestore_db.get_all(doc_refs))
    return templates.TemplateResponse('task.html', { 'request': request, 'user_token': user_token, 'error_message': None, 'board_id': board_id, 'task': task_ref.get(), 'task_id': task_id, 'users_list': creator + users })

@app.post("/update-task/{board_id}/{task_id}", response_class=RedirectResponse)    
async def updateTaskPost(request: Request, board_id: str, task_id: str):
    id_token = request.cookies.get("token")
    user_token = validateFirebaseToken(id_token)
    if not user_token:
        return RedirectResponse('/login')
    if not task_id:
        return RedirectResponse('/')
    form = await request.form()
    if not board_id:
        return RedirectResponse('/')
    task_ref = firestore_db.collection('tasks').document(task_id)
    if not task_ref.get().exists:
        return RedirectResponse('/', status_code=status.HTTP_302_FOUND)
    task = list(firestore_db.collection('tasks').where('name', '==', form['name']).stream())
    if task and task[0].id != task_id:
        return templates.TemplateResponse('task.html', {'request': request, 'user_token': user_token, 'error_message': 'Task name already exists', 'board_id': board_id, 'task': form, 'task_id': task_id })
    task_ref.update({
        'name': form['name'],
        'dueDate': form['dueDate'],
        'board_id': board_id,
        'executors': form.getlist('executors'),
        'finished': True if form.get('finished') else False
    })
    return RedirectResponse('/board/{}'.format(board_id), status_code=status.HTTP_302_FOUND)

@app.get("/delete-task/{task_id}", response_class=RedirectResponse)
async def deleteTask(request: Request, task_id: str):
    id_token = request.cookies.get("token")
    user_token = validateFirebaseToken(id_token)
    if not user_token:
        return RedirectResponse('/login')
    if not task_id:
        return RedirectResponse('/')
    query_params = request.query_params
    board_id = query_params.get("board_id", '')
    if not board_id:
        return RedirectResponse('/')
    task_ref = firestore_db.collection('tasks').document(task_id)
    if not task_ref.get().exists:
        return RedirectResponse('/board/{}'.format(board_id), status_code=status.HTTP_302_FOUND)
    task_ref.delete()
    return RedirectResponse('/board/{}'.format(board_id), status_code=status.HTTP_302_FOUND)

@app.get("/add-board-users", response_class=HTMLResponse)
async def addUsers(request: Request):
    id_token = request.cookies.get("token")
    user_token = validateFirebaseToken(id_token)
    if not user_token:
        return RedirectResponse('/login')
    
    query_params = request.query_params
    board_id = query_params.get("board_id", '')
    
    board = firestore_db.collection('boards').document(board_id)
    if not board.get().exists:
        return RedirectResponse('/', status_code=status.HTTP_302_FOUND)
    board_data = board.get().to_dict()
    user_ids = board_data.get('users', []) 
    
    all_users = firestore_db.collection('users').stream()
    filtered_users = [doc for doc in all_users if doc.id != user_token['user_id']]

    return templates.TemplateResponse('add-users.html', { 'request': request, 'user_token': user_token, 'error_message': None, 'board_id': board_id, 'users_list': list(filtered_users), 'chosen_users': list(user_ids)})

@app.post("/add-board-users", response_class=RedirectResponse)
async def addUsersPost(request: Request):
    id_token = request.cookies.get("token")
    user_token = validateFirebaseToken(id_token)
    if not user_token:
        return RedirectResponse('/login')
    
    query_params = request.query_params
    board_id = query_params.get("board_id", '')
    
    form = await request.form()
    
    board_ref = firestore_db.collection('boards').document(board_id)
    if not board_ref.get().exists:
        return RedirectResponse('/', status_code=status.HTTP_302_FOUND)
    
    user_ids = form.getlist('users') or []
    tasks_ref = list(firestore_db.collection('tasks').where('board_id', '==', board_id).stream())
    
    transaction = firestore_db.transaction()
    board_data = board_ref.get().to_dict()
    creator = [board_data.get('createdBy')]
    for task in tasks_ref:
        task_data = task.to_dict()
        executors = task_data.get('executors', [])
        filtered_executors = [uid for uid in executors if uid in user_ids + creator]
        if filtered_executors != executors:
            task_ref = firestore_db.collection('tasks').document(task.id)
            transaction.update(task_ref, {'executors': filtered_executors})     
    transaction.update(board_ref, {'users': user_ids})
    transaction.commit()

    return RedirectResponse('/board/{}'.format(board_id), status_code=status.HTTP_302_FOUND)