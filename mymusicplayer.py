# musictool/mymusicplayer.py
from . import songsfromweb as sfw
from .vlc_player import play_in_background
import sys

def input_search(search_str : str) -> str:
    try:
        results = sfw.songs(search_str)
        if not results:
            return f"没有搜到跟「{search_str}」相关的歌曲"
            
        song = results[0]
        _, surl = sfw.player(song["链接"])
        
        if not surl:
            return f"找到了《{song['歌名']}》，但没有拿到可播放的地址"
            
        play_in_background(surl)
        return f"已加入后台播放列表：{song['歌名']} - {song['歌手']}"
        
    except Exception as e:
        # 把真实报错打印到黑框里，但返回给 AI 时是温和的提示
        sys.stderr.write(f"❌ 抓取/播放 {search_str} 失败: {str(e)}\n")
        return f"抱歉，搜索或播放《{search_str}》时遇到了一些问题，请稍后再试。"