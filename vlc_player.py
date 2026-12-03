import vlc
import threading
import queue
import time
import sys

class _VlcPlayerQueue:
    """带队列的 VLC 播放器，一首播完自动播下一首"""
    def __init__(self):
        self._instance = vlc.Instance("--no-video", "--quiet")
        self._player = self._instance.media_player_new()
        
        # 核心：任务队列
        self._queue = queue.Queue()
        
        # 启动后台守护线程，默默监听队列
        self._thread = threading.Thread(target=self._worker, daemon=True)
        self._thread.start()

    def _worker(self):
        """消费者：死循环从队列拿歌播放"""
        while True:
            # 队列为空时，最多阻塞1秒，防止死锁
            try:
                url = self._queue.get(timeout=1)
            except queue.Empty:
                continue
                
            if url == "QUIT":
                break

            try:
                # 1. 加载并播放
                media = self._instance.media_new(url)
                self._player.set_media(media)
                self._player.play()
                sys.stderr.write(f"▶️ 开始播放: {url}\n")

                # 2. 核心魔法：等待这首歌播完，再拿下一首
                # 不断检查状态，只要还在播放/缓冲中，就等待
                while True:
                    state = self._player.get_state()
                    if state in [vlc.State.Ended, vlc.State.Error, vlc.State.Stopped]:
                        break
                    time.sleep(1) # 每秒检查一次，不耗CPU
                    
            except Exception as e:
                sys.stderr.write(f"播放报错: {e}\n")
            finally:
                self._queue.task_done()

    def enqueue(self, url: str):
        """生产者：把歌丢进队列，瞬间返回"""
        if url:
            self._queue.put(url)
            
    def stop(self):
        """立刻停止当前播放"""
        self._player.stop()

    def next_song(self):
        """切歌：停掉当前播放，后台线程会自动去拿下一首"""
        # 只要正在播放，就强行 stop 掉
        if self._player.is_playing():
            self._player.stop()
            sys.stderr.write("⏭️ 收到切歌指令，正在切歌...\n")

# 全局单例
_player_queue_instance = None

def play_in_background(url: str):
    """对外暴露的接口：丢进队列"""
    global _player_queue_instance
    if _player_queue_instance is None:
        _player_queue_instance = _VlcPlayerQueue()
    _player_queue_instance.enqueue(url)