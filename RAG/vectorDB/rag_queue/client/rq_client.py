from redis import Redis
from rq import Queue

redis_client = Redis(host="localhost", port=6379, db=0)
queue = Queue("default", connection=redis_client)


