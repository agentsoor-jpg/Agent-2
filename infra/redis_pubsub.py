"""Redis Pub/Sub helper (simple wrapper)"""
import os
import threading
import time
from loguru import logger
import redis

class RedisPubSub:
    def __init__(self, url: str = None):
        self.url = url or os.getenv("REDIS_URL", "redis://localhost:6379")
        self.client = redis.from_url(self.url)
        self.pubsub = self.client.pubsub(ignore_subscribe_messages=True)
        self.listeners = {}
        self._listener_thread = None

    def publish(self, channel: str, message: str):
        return self.client.publish(channel, message)

    def subscribe(self, channel: str, callback):
        self.listeners[channel] = callback
        self.pubsub.subscribe(channel)
        if self._listener_thread is None:
            self._start_listener()

    def _start_listener(self):
        def run():
            logger.info("Starting Redis listener thread")
            for message in self.pubsub.listen():
                if message is None:
                    time.sleep(0.1)
                    continue
                chan = message.get("channel")
                data = message.get("data")
                if isinstance(chan, bytes):
                    chan = chan.decode()
                if isinstance(data, bytes):
                    data = data.decode()
                cb = self.listeners.get(chan)
                if cb:
                    try:
                        cb(chan, data)
                    except Exception as e:
                        logger.exception("Error in pubsub callback")
        self._listener_thread = threading.Thread(target=run, daemon=True)
        self._listener_thread.start()
