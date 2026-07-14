from pathlib import Path
import json
import re
import shutil
import hashlib
import streamlit as st
import streamlit.components.v1 as components

BASE_DIR = Path(__file__).parent
MATERIALS_DIR = BASE_DIR / "materials"


def read_text(path: Path) -> str:
    if not path.exists():
        return ""

    for enc in ["utf-8-sig", "utf-8", "utf-16", "cp932", "gb18030"]:
        try:
            return path.read_text(encoding=enc)
        except Exception:
            pass

    return path.read_text(encoding="utf-8", errors="ignore")


def write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def save_uploaded_file(uploaded_file, save_path: Path):
    save_path.parent.mkdir(parents=True, exist_ok=True)
    with open(save_path, "wb") as f:
        f.write(uploaded_file.getbuffer())


def youtube_to_video_id(url: str) -> str:
    url = url.strip()

    if "youtube.com/watch?v=" in url:
        return url.split("watch?v=")[1].split("&")[0]

    if "youtu.be/" in url:
        return url.split("youtu.be/")[1].split("?")[0]

    if "youtube.com/embed/" in url:
        return url.split("youtube.com/embed/")[1].split("?")[0]

    return ""


def srt_time_to_seconds(time_text: str) -> float:
    time_text = time_text.strip().replace(",", ".")
    h, m, s = time_text.split(":")
    return int(h) * 3600 + int(m) * 60 + float(s)


def find_srt_path(folder: Path) -> Path:
    bilingual = folder / "bilingual.srt"
    if bilingual.exists():
        return bilingual

    srt_files = sorted(folder.glob("*.srt"))
    if srt_files:
        return srt_files[0]

    return bilingual


def parse_srt(path: Path):
    content = read_text(path)

    if not content.strip():
        return []

    content = content.replace(chr(65279), "")
    content = content.replace("\r\n", "\n").replace("\r", "\n")
    content = content.replace("－＞", "-->").replace("→", "-->")

    pattern = re.compile(
        r"(?:^|\n)\s*(?:\d+\s*\n)?"
        r"(\d{2}:\d{2}:\d{2}[,.]\d{3})\s*-->\s*(\d{2}:\d{2}:\d{2}[,.]\d{3})\s*\n"
        r"(.*?)(?=\n\s*(?:\d+\s*\n)?\d{2}:\d{2}:\d{2}[,.]\d{3}\s*-->|$)",
        re.S,
    )

    subtitles = []

    for i, m in enumerate(pattern.finditer(content), start=1):
        start_text = m.group(1).strip()
        end_text = m.group(2).strip()
        text = m.group(3).strip()

        text_lines = [line.strip() for line in text.splitlines() if line.strip()]
        text = "\n".join(text_lines)

        try:
            start = srt_time_to_seconds(start_text)
            end = srt_time_to_seconds(end_text)
        except Exception:
            continue

        subtitles.append(
            {
                "index": str(i),
                "start": start,
                "end": end,
                "text": text,
            }
        )

    return subtitles


def list_materials():
    MATERIALS_DIR.mkdir(parents=True, exist_ok=True)
    folders = [p for p in MATERIALS_DIR.iterdir() if p.is_dir()]
    return sorted(folders, key=lambda x: x.name)


def split_bilingual_text(text: str):
    lines = [line.strip() for line in text.splitlines() if line.strip()]

    cleaned = []
    for line in lines:
        line = re.sub(r"^(JP|JA|日文|日本語)\s*[:：]?\s*", "", line, flags=re.I)
        line = re.sub(r"^(CN|ZH|中文|中国語)\s*[:：]?\s*", "", line, flags=re.I)
        cleaned.append(line.strip())

    japanese = cleaned[0] if len(cleaned) >= 1 else ""
    chinese = cleaned[1] if len(cleaned) >= 2 else ""

    return japanese, chinese


def make_subtitle_data(subs):
    result = []

    for sub in subs:
        japanese, chinese = split_bilingual_text(sub["text"])

        result.append(
            {
                "start": sub["start"],
                "end": sub["end"],
                "japanese": japanese,
                "chinese": chinese,
            }
        )

    return result



def youtube_basic_player(youtube_url: str):
    video_id = youtube_to_video_id(youtube_url)

    if not video_id:
        st.error("YouTube link is invalid. Please check the saved link.")
        st.code(youtube_url)
        return

    html = f"""
    <iframe
        width="100%"
        height="420"
        src="https://www.youtube.com/embed/{video_id}?rel=0&modestbranding=1&playsinline=1"
        title="YouTube video player"
        frameborder="0"
        allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share"
        allowfullscreen>
    </iframe>
    """

    components.html(html, height=440)


def youtube_rolling_player(youtube_url: str, subs):
    video_id = youtube_to_video_id(youtube_url)

    if not video_id:
        st.error("无法识别 YouTube 链接。")
        return

    subtitle_data = make_subtitle_data(subs)
    subs_json = json.dumps(subtitle_data, ensure_ascii=False)

    html = f"""
<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<style>
  body {{
    margin: 0;
    font-family: Arial, "Microsoft YaHei", sans-serif;
  }}

  .top-layout {{
    display: grid;
    grid-template-columns: 65% 35%;
    gap: 16px;
    align-items: start;
  }}

  .video-area {{
    position: sticky;
    top: 0;
    z-index: 10;
    background: white;
  }}

  iframe {{
    width: 100%;
    height: 420px;
    border: 0;
    background: #000;
  }}

  .control-box {{
    margin-top: 10px;
    margin-bottom: 10px;
    padding: 10px 12px;
    border: 1px solid #ddd;
    border-radius: 12px;
    background: #f8f8f8;
    font-size: 14px;
  }}

  .control-row {{
    display: flex;
    align-items: center;
    gap: 12px;
    flex-wrap: wrap;
    margin-bottom: 8px;
  }}

  button {{
    padding: 6px 13px;
    border-radius: 8px;
    border: 1px solid #bbb;
    background: white;
    cursor: pointer;
  }}

  button:hover {{
    background: #eef3ff;
  }}

  select {{
    padding: 6px 10px;
    border-radius: 8px;
    border: 1px solid #bbb;
    background: white;
  }}

  .right-panel {{
    height: 610px;
    display: flex;
    flex-direction: column;
    gap: 10px;
  }}

  .subtitle-box {{
    flex: 1;
    overflow-y: auto;
    border: 1px solid #ddd;
    border-radius: 12px;
    padding: 12px;
    background: #fafafa;
  }}

  .note-box {{
    height: 220px;
    border: 1px solid #ddd;
    border-radius: 12px;
    padding: 10px;
    background: #fafafa;
  }}

  .note-title {{
    font-weight: bold;
    margin-bottom: 8px;
  }}

  textarea {{
    width: 100%;
    height: 150px;
    resize: vertical;
    box-sizing: border-box;
    border: 1px solid #ccc;
    border-radius: 8px;
    padding: 8px;
    font-family: Arial, "Microsoft YaHei", sans-serif;
    font-size: 14px;
  }}

  .sub-item {{
    padding: 12px 14px;
    margin-bottom: 8px;
    border-radius: 10px;
    cursor: pointer;
    white-space: pre-line;
    line-height: 1.8;
    color: #333;
    background: white;
    border: 1px solid #eee;
    font-size: 17px;
  }}

  .sub-item:hover {{
    background: #f0f4ff;
  }}

  .active {{
    background: #fff2cc !important;
    border: 2px solid #f0b400;
    font-weight: bold;
  }}

  .debug {{
    font-size: 12px;
    color: #666;
    margin-bottom: 6px;
  }}
</style>
</head>

<body>
  <div class="top-layout">
    <div class="video-area">
      <iframe
        id="ytplayer"
        src="https://www.youtube.com/embed/{video_id}?enablejsapi=1&rel=0&modestbranding=1&playsinline=1"
        allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share"
        allowfullscreen>
      </iframe>

      <div class="control-box">
        <div class="control-row">
          <label>
            <input type="checkbox" id="loopCheck">
            Loop
          </label>

          <button onclick="setStart()">Start</button>
          <button onclick="setEnd()">End</button>
        </div>

        <div class="control-row">
          <label>Subtitles:</label>
          <select id="subtitleMode" onchange="changeSubtitleMode()">
            <option value="both">Bilingual</option>
            <option value="ja">Japanese</option>
            <option value="zh">Chinese</option>
            <option value="none">Off</option>
          </select>
        </div>
      </div>
    </div>

    <div class="right-panel">
      <div class="subtitle-box" id="subtitleBox">
        <div class="debug" id="subtitleDebug"></div>
        <div id="subtitleList"></div>
      </div>

      <div class="note-box">
        <div class="note-title">Notes</div>
        <textarea id="quickNote" placeholder="Write quick notes while watching..."></textarea>
        <button onclick="saveQuickNote()">Save</button>
      </div>
    </div>
  </div>

<script>
  const subtitles = {subs_json};
  const noteKey = "quick_note_{video_id}";

  let player = null;
  let currentIndex = -1;
  let loopA = null;
  let loopB = null;
  let subtitleMode = "both";

  function formatSubtitle(sub) {{
    if (subtitleMode === "none") return "";
    if (subtitleMode === "ja") return sub.japanese || "";
    if (subtitleMode === "zh") return sub.chinese || "";

    let parts = [];
    if (sub.japanese) parts.push(sub.japanese);
    if (sub.chinese) parts.push(sub.chinese);
    return parts.join("\\n");
  }}

  function renderSubtitles() {{
    const list = document.getElementById("subtitleList");
    const debug = document.getElementById("subtitleDebug");

    if (!list) return;

    list.innerHTML = "";
    if (debug) debug.textContent = "Loaded subtitles: " + subtitles.length;

    if (subtitleMode === "none") {{
      return;
    }}

    if (!subtitles || subtitles.length === 0) {{
      list.innerHTML = "<p>No subtitles loaded.</p>";
      return;
    }}

    subtitles.forEach((sub, i) => {{
      const displayText = formatSubtitle(sub);
      if (!displayText.trim()) return;

      const div = document.createElement("div");
      div.className = "sub-item";
      div.id = "sub-" + i;
      div.textContent = displayText;

      div.onclick = () => {{
        loopA = sub.start;
        loopB = sub.end;
        document.getElementById("loopCheck").checked = true;

        if (player && player.seekTo) {{
          player.seekTo(loopA, true);
          player.playVideo();
        }}
      }};

      list.appendChild(div);
    }});
  }}

  function changeSubtitleMode() {{
    subtitleMode = document.getElementById("subtitleMode").value;
    renderSubtitles();
    currentIndex = -1;
    updateActiveSubtitle();
  }}

  function onYouTubeIframeAPIReady() {{
    player = new YT.Player("ytplayer", {{
      events: {{
        "onReady": function() {{
          setInterval(updateActiveSubtitle, 300);
          setInterval(checkLoop, 200);
        }}
      }}
    }});
  }}

  window.onYouTubeIframeAPIReady = onYouTubeIframeAPIReady;

  function loadYouTubeAPI() {{
    const tag = document.createElement("script");
    tag.src = "https://www.youtube.com/iframe_api";
    document.head.appendChild(tag);
  }}

  function updateActiveSubtitle() {{
    if (!player || !player.getCurrentTime) return;
    if (subtitleMode === "none") return;

    const t = player.getCurrentTime();
    let newIndex = -1;

    for (let i = 0; i < subtitles.length; i++) {{
      if (t >= subtitles[i].start && t <= subtitles[i].end) {{
        newIndex = i;
        break;
      }}
    }}

    if (newIndex !== currentIndex) {{
      if (currentIndex >= 0) {{
        const oldEl = document.getElementById("sub-" + currentIndex);
        if (oldEl) oldEl.classList.remove("active");
      }}

      currentIndex = newIndex;

      if (currentIndex >= 0) {{
        const newEl = document.getElementById("sub-" + currentIndex);
        const box = document.getElementById("subtitleBox");

        if (newEl) {{
          newEl.classList.add("active");
          box.scrollTo({{
            top: newEl.offsetTop - box.offsetTop - 90,
            behavior: "smooth"
          }});
        }}
      }}
    }}
  }}

  function getCurrentTime() {{
    if (!player || !player.getCurrentTime) return 0;
    return player.getCurrentTime();
  }}

  function setStart() {{
    loopA = getCurrentTime();
  }}

  function setEnd() {{
    loopB = getCurrentTime();
  }}

  function checkLoop() {{
    const enabled = document.getElementById("loopCheck").checked;
    if (!enabled || !player || !player.getCurrentTime) return;
    if (loopA === null || loopB === null) return;
    if (loopB <= loopA) return;

    const t = player.getCurrentTime();

    if (t >= loopB) {{
      player.seekTo(loopA, true);
      player.playVideo();
    }}
  }}

  function loadQuickNote() {{
    const saved = localStorage.getItem(noteKey);
    if (saved) {{
      document.getElementById("quickNote").value = saved;
    }}
  }}

  function saveQuickNote() {{
    const text = document.getElementById("quickNote").value;
    localStorage.setItem(noteKey, text);
  }}

  renderSubtitles();
  loadQuickNote();
  loadYouTubeAPI();
</script>
</body>
</html>
"""

    components.html(html, height=650)


def show_plain_subtitles(subs):
    subtitle_data = make_subtitle_data(subs)

    if not subtitle_data:
        return

    st.subheader("字幕")

    for sub in subtitle_data:
        parts = []
        if sub["japanese"]:
            parts.append(sub["japanese"])
        if sub["chinese"]:
            parts.append(sub["chinese"])

        text = "\n".join(parts)

        if text.strip():
            st.write(text)
            st.divider()


def upload_page():
    st.header("上传新素材")

    material_name = st.text_input(
        "素材文件夹名称",
        placeholder="for example: interview_02 or news_01"
    )

    source_type = st.radio(
        "视频来源",
        ["上传本地视频", "粘贴 YouTube 链接"]
    )

    video_file = None
    youtube_url = ""

    if source_type == "上传本地视频":
        video_file = st.file_uploader(
            "上传视频文件",
            type=["mp4", "mov", "m4v", "webm"]
        )
    else:
        youtube_url = st.text_input(
            "YouTube 链接",
            placeholder="https://www.youtube.com/watch?v=xxxx"
        )

    bilingual_srt_file = st.file_uploader(
        "上传双语字幕 SRT",
        type=["srt"]
    )

    note_text = st.text_area(
        "初始 Markdown 笔记",
        value="",
        height=200
    )

    if st.button("保存素材"):
        if not material_name:
            st.error("请先输入素材文件夹名称。")
            return

        safe_name = material_name.strip().replace(" ", "_")
        folder = MATERIALS_DIR / safe_name
        folder.mkdir(parents=True, exist_ok=True)

        if source_type == "上传本地视频":
            if video_file is not None:
                save_uploaded_file(video_file, folder / "video.mp4")
        else:
            if youtube_url.strip():
                write_text(folder / "youtube_url.txt", youtube_url.strip())

        if bilingual_srt_file is not None:
            save_uploaded_file(bilingual_srt_file, folder / "bilingual.srt")

        write_text(folder / "note.md", note_text)

        st.success(f"素材 {safe_name} 已保存。")


def edit_page():
    st.header("修改已有素材")

    materials = list_materials()

    if not materials:
        st.warning("还没有素材可以修改。")
        return

    selected_name = st.selectbox(
        "选择要修改的素材",
        [p.name for p in materials]
    )

    folder = MATERIALS_DIR / selected_name

    video_path = folder / "video.mp4"
    youtube_url_path = folder / "youtube_url.txt"
    srt_path = folder / "bilingual.srt"
    note_path = folder / "note.md"

    st.subheader("当前状态")

    if video_path.exists():
        st.success("已有本地视频：video.mp4")
    elif youtube_url_path.exists():
        st.success("已有 YouTube 链接")
    else:
        st.warning("还没有视频或 YouTube 链接。")

    found_srt = find_srt_path(folder)
    if found_srt.exists():
        st.success(f"已有字幕：{found_srt.name}")
    else:
        st.warning("还没有 SRT 字幕。")

    st.divider()

    st.subheader("修改视频来源")

    source_type = st.radio(
        "选择要修改的视频来源",
        ["不修改", "替换为本地视频", "替换为 YouTube 链接"],
        key="edit_source_type"
    )

    if source_type == "替换为本地视频":
        new_video = st.file_uploader(
            "上传新视频",
            type=["mp4", "mov", "m4v", "webm"],
            key="edit_video"
        )

        if st.button("保存新视频"):
            if new_video is None:
                st.error("请先选择视频文件。")
            else:
                save_uploaded_file(new_video, video_path)
                if youtube_url_path.exists():
                    youtube_url_path.unlink()
                st.success("视频已替换为本地视频。")

    elif source_type == "替换为 YouTube 链接":
        current_url = read_text(youtube_url_path)
        new_url = st.text_input(
            "新的 YouTube 链接",
            value=current_url,
            key="edit_youtube_url"
        )

        if st.button("保存 YouTube 链接"):
            if not new_url.strip():
                st.error("请输入 YouTube 链接。")
            else:
                write_text(youtube_url_path, new_url.strip())
                if video_path.exists():
                    video_path.unlink()
                st.success("YouTube 链接已保存。")

    st.divider()

    st.subheader("补传 / 替换字幕")

    new_srt = st.file_uploader(
        "上传新的 SRT 字幕",
        type=["srt"],
        key="edit_srt"
    )

    if st.button("保存字幕"):
        if new_srt is None:
            st.error("请先选择 SRT 字幕文件。")
        else:
            save_uploaded_file(new_srt, srt_path)
            st.success("字幕已保存为 bilingual.srt。")

    st.divider()

    st.subheader("修改初始 Markdown 笔记")

    current_note = read_text(note_path)
    edited_note = st.text_area(
        "笔记",
        value=current_note,
        height=300,
        key="edit_note"
    )

    if st.button("保存修改后的笔记"):
        write_text(note_path, edited_note)
        st.success("笔记已保存。")

    st.divider()

    st.subheader("删除素材")

    st.warning("删除后，这个素材文件夹会从电脑中删除。")

    confirm_delete = st.checkbox(
        f"我确认要删除素材：{selected_name}"
    )

    if st.button("删除这个素材"):
        if not confirm_delete:
            st.error("请先勾选确认删除。")
        else:
            shutil.rmtree(folder)
            st.success(f"已删除素材：{selected_name}。请刷新页面。")

def dictation_module(selected_folder: Path):
    dictation_path = selected_folder / "dictation.md"
    storage_key = "dictation_text_" + selected_folder.name

    if storage_key not in st.session_state:
        if dictation_path.exists():
            st.session_state[storage_key] = read_text(dictation_path)
        else:
            st.session_state[storage_key] = ""

    st.markdown("---")
    st.markdown("## 精听练习")

    st.caption("把你听到的内容写在这里。支持红字、删除线、字体大小和颜色。")

    col1, col2, col3, col4 = st.columns(4)

    with col1:
        if st.button("红字", key="insert_red_" + selected_folder.name):
            st.session_state[storage_key] += '\n<span style="color:red">这里写红字</span>\n'

    with col2:
        if st.button("删除线", key="insert_strike_" + selected_folder.name):
            st.session_state[storage_key] += "\n~~这里写删除线~~\n"

    with col3:
        if st.button("大字", key="insert_large_" + selected_folder.name):
            st.session_state[storage_key] += '\n<span style="font-size:24px">这里写大字</span>\n'

    with col4:
        if st.button("蓝字", key="insert_blue_" + selected_folder.name):
            st.session_state[storage_key] += '\n<span style="color:blue">这里写蓝字</span>\n'

    st.text_area(
        "精听输入栏",
        key=storage_key,
        height=260,
        placeholder="这里输入你听到的日语内容。"
    )

    save_col, clear_col = st.columns(2)

    with save_col:
        if st.button("保存精听内容", key="save_dictation_" + selected_folder.name):
            dictation_path.write_text(st.session_state[storage_key], encoding="utf-8")
            st.success("已保存。")

    with clear_col:
        if st.button("清空", key="clear_dictation_" + selected_folder.name):
            st.session_state[storage_key] = ""
            dictation_path.write_text("", encoding="utf-8")
            st.rerun()

    if st.session_state[storage_key].strip():
        st.markdown("### 预览")
        st.markdown(st.session_state[storage_key], unsafe_allow_html=True)

    with st.expander("格式示例"):
        st.markdown(
            """
红字：

```html
<span style="color:red">这里是红字</span>

def library_page():
    materials = list_materials()

    if not materials:
        st.warning("\u8fd8\u6ca1\u6709\u7d20\u6750\u3002\u8bf7\u5148\u5230 Upload \u9875\u9762\u4e0a\u4f20\u3002")
        return

    material_names = [p.name for p in materials]

    if "selected_material" not in st.session_state:
        st.session_state.selected_material = material_names[0]

    if st.session_state.selected_material not in material_names:
        st.session_state.selected_material = material_names[0]

    selected_name = st.session_state.selected_material
    selected_folder = MATERIALS_DIR / selected_name

    video_path = selected_folder / "video.mp4"
    youtube_url_path = selected_folder / "youtube_url.txt"
    srt_path = find_srt_path(selected_folder)
    note_path = selected_folder / "note.md"

    subs = parse_srt(srt_path)

    st.header(selected_name)

    if srt_path.exists():
        st.caption(f"Subtitle file: {srt_path.name} / Count: {len(subs)}")
    else:
        st.warning("No SRT subtitle file found.")

    if srt_path.exists() and not subs:
        st.warning("SRT file found, but no subtitles were parsed. Please check the SRT format.")

    if youtube_url_path.exists():
        youtube_url = read_text(youtube_url_path)

        if subs:
            youtube_rolling_player(youtube_url, subs)
        else:
            youtube_basic_player(youtube_url)

    elif video_path.exists():
        st.video(str(video_path))

        if subs:
            show_plain_subtitles(subs)

    else:
        st.warning("No video.mp4 or YouTube link found for this material.")

    current_note = read_text(note_path)

    if current_note.strip():
        st.markdown("### Markdown Notes")
        st.markdown(current_note)


    dictation_module(selected_folder)

def main():
    st.set_page_config(
        page_title="Japanese Video Library",
        layout="wide"
    )

    st.title("\u65e5\u8bed\u89c6\u9891\u7d20\u6750\u5e93")

    if "page" not in st.session_state:
        st.session_state.page = "Library"

    st.sidebar.title("Menu")

    if st.sidebar.button("Library", key="nav_library", use_container_width=True):
        st.session_state.page = "Library"
        st.rerun()

    if st.sidebar.button("Upload", key="nav_upload", use_container_width=True):
        st.session_state.page = "Upload"
        st.rerun()

    if st.sidebar.button("Edit", key="nav_edit", use_container_width=True):
        st.session_state.page = "Edit"
        st.rerun()

    st.sidebar.divider()

    materials = list_materials()

    if materials:
        st.sidebar.markdown("### Materials")

        material_names = [p.name for p in materials]

        if "selected_material" not in st.session_state:
            st.session_state.selected_material = material_names[0]

        if st.session_state.selected_material not in material_names:
            st.session_state.selected_material = material_names[0]

        for i, name in enumerate(material_names):
            if name == st.session_state.selected_material:
                label = "\u25b6 " + name
            else:
                label = name

            safe_key = str(i) + "_" + hashlib.md5(name.encode("utf-8")).hexdigest()[:10]

            if st.sidebar.button(
                label,
                key="material_button_" + safe_key,
                use_container_width=True
            ):
                st.session_state.selected_material = name
                st.session_state.page = "Library"
                st.rerun()
    else:
        st.sidebar.info("No materials yet.")

    if st.session_state.page == "Upload":
        upload_page()
    elif st.session_state.page == "Edit":
        edit_page()
    else:
        library_page()


if __name__ == "__main__":
    main()
