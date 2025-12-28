from flet import (
    app,
    Page,
    IconButton,
    TextField,
    Row,
    icons,
    Column,
    Dropdown,
    dropdown,
    Text,
    ElevatedButton,
    ProgressRing,
    ProgressBar,
    AlertDialog,
    TextButton,
)

import subprocess
import shlex
import yt_dlp
import os
import re


class aplicacion:
    def __init__(self):
        app(target=self.main)

    def buscar(self, c):
        self.ring.visible, self.search.icon = True, icons.DOWNLOADING
        self.title.value = "Obteniendo informacion . . ."
        self.videos.options, self.audios.options = [], []
        self.block(True)
        with yt_dlp.YoutubeDL() as yld:
            info = yld.extract_info(self.url.value, download=False)
            self.title.value = info["title"]
            for i in yld.sanitize_info(info)["formats"]:
                if "audio" in i["format"]:
                    self.audios.options.append(dropdown.Option(i["format"]))
                else:
                    self.videos.options.append(dropdown.Option(i["format"]))
        self.ring.visible, self.search.icon = False, icons.SEARCH
        self.block(False)

    def disable(self, valor: bool, *args):
        for i in args:
            i.disabled = valor

    def get_duration(self, filename: str):
        return float(
            subprocess.run(
                f'ffprobe -v error -show_entries format=duration -of default=noprint_wrappers=1:nokey=1 "{filename}"',
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                shell=True,
            ).stdout
            or 0
        )

    def ffmpeg(self, input_file: str, output_file: str):
        total = self.get_duration(input_file)
        process = subprocess.Popen(
            shlex.split(f'ffmpeg -i "{input_file}" "{output_file}"'),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            bufsize=1,
            universal_newlines=True,
        )
        tipo = output_file.split(".")[-1]
        while process.poll() is None:
            line = process.stderr.readline()
            if line:
                frame = line.strip()
                if "size" in frame:
                    timer = frame.split("=")[2].replace(" bitrate", "").split(":")
                    actual = (
                        float(timer[0] or 0) * 3600
                        + float(timer[1]) * 60
                        + float(timer[2])
                    )
                    self.progress.value = round(actual / total, 2)
                    self.status.value = (
                        f"[Convirtiendo a {tipo}] {int(self.progress.value*100)}%"
                    )
            self.page.update()

    def combine_mp3_4(self, video_file: str, audio_file, output_file: str):
        self.tot_n_frames = int(
            subprocess.run(
                shlex.split(
                    f'ffprobe -v error -select_streams v:0 -count_packets -show_entries stream=nb_read_packets -of csv=p=0 "{video_file}"'
                ),
                stdout=subprocess.PIPE,
            ).stdout
        )

        process = subprocess.Popen(
            shlex.split(
                f'ffmpeg -i "{video_file}" -i "{audio_file}" -c:v libx264 -c:a libmp3lame "{output_file}"'
            ),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            bufsize=1,
            universal_newlines=True,
        )

        while process.poll() is None:
            line = process.stderr.readline()
            if line:
                if line.strip().startswith("frame="):
                    frame = line.strip().partition("=")[-1]
                    self.progress.value = round(
                        int(frame.split("fps")[0]) / self.tot_n_frames, 2
                    )
                    self.status.value = (
                        f"[Combinando audio y video] {int(self.progress.value*100)}%"
                    )
            self.page.update()

        if process.returncode != 0:
            self.alert("Error", f"Código de error: {process.returncode}")

    def my_hook(self, d):
        self.filename = d["filename"]
        if d["status"] == "downloading":
            byte = 0
            for i in d:
                if "_percent_str" in i:
                    percentage_string = re.sub(r"\x1b\[[0-9;]*m", "", d[i])
                    byte = float(percentage_string.strip("%"))
            if int(byte) > 0:
                self.status.value = f"[Descargando] {byte}%"
                self.progress.value = int(byte) / 100
            else:
                self.progress.value = None
        else:
            self.progress.value = 100
        self.page.update()

    def alert(self, titulo: str, texto: str):
        self.dialog.title, self.dialog.content = Text(titulo), Text(texto)
        self.page.dialog = self.dialog
        self.dialog.open = True
        self.page.update()

    def progress_end(self):
        self.progress.value = 100
        self.page.update()

    def progress_start(self):
        self.progress.value = None
        self.page.update()

    def download_default(self, format: str, status: str) -> str:
        self.change_status(status)
        with yt_dlp.YoutubeDL(
            {"format": format, "progress_hooks": [self.my_hook]}
        ) as ydl:
            ydl.download(self.url.value)
        self.change_status("Null")
        return self.filename

    def download_video(self, c):
        self.block(True)
        self.download_default(self.videos.value.split(" ")[0], "Dscargando Video")
        self.progress_start()
        self.change_status("Convirtiendo a mp4")
        self.ffmpeg(self.filename, self.filename + ".mp4")
        os.remove(self.filename)
        self.progress_end()
        self.change_status("Null")
        self.alert("Descarga Terminada", self.filename + ".mp4")
        self.block(False)

    def download_audio(self, c):
        self.block(True)
        self.download_default(self.audios.value.split(" ")[0], "Descargando Audio")
        self.progress_start()
        self.change_status("Convirtiendo a mp3")
        self.ffmpeg(self.filename, self.filename + ".mp3")
        os.remove(self.filename)
        self.progress_end()
        self.change_status("Null")
        self.alert("Descarga Terminada", self.filename + ".mp3")
        self.block(False)

    def download_stream(self, c):
        self.block(True)
        name1 = self.download_default(
            self.videos.value.split(" ")[0], "Descargando audio"
        )
        name2 = self.download_default(
            self.audios.value.split(" ")[0], "Descargando video"
        )
        self.change_status("Combinando audio y video")
        self.combine_mp3_4(name1, name2, name1 + "_stream.mp4")
        os.remove(name1)
        os.remove(name2)
        self.change_status("Null")
        self.alert("Descarga Terminada", f"{name1 + '_stream.mp4'}")
        self.block(False)

    def block(self, valor: bool):
        self.disable(
            valor,
            self.url,
            self.search,
            self.videos,
            self.audios,
            self.down,
            self.down_audio,
            self.down_video,
        )
        self.page.update()

    def change_status(self, text: str):
        self.status.value = f"[{text}]"
        self.page.update()

    def main(self, pagina: Page):
        self.page = pagina
        self.page.title = "Descargador de Videos"
        self.page.window_width, self.page.window_height = 400, 600

        def close_dlg(c):
            self.dialog.open = False
            self.page.update()

        self.dialog = AlertDialog(
            modal=True,
            title=Text("..."),
            content=Text("..."),
            actions=[TextButton("Cerrar", on_click=close_dlg)],
        )
        self.url = TextField(hint_text="Url...", expand=True)
        self.search = IconButton(icon=icons.SEARCH, on_click=self.buscar)
        self.ring = ProgressRing(visible=False)

        self.title = Text("Titulo del video . . .")

        self.videos = Dropdown(options=[], hint_text="Videos")
        self.audios = Dropdown(options=[], hint_text="Audios")

        self.down = ElevatedButton(
            text="Descargar video y audio",
            icon=icons.DOWNLOAD,
            on_click=self.download_stream,
            disabled=True,
        )
        self.down_audio = ElevatedButton(
            text="Descargar solo audio",
            icon=icons.DOWNLOAD,
            on_click=self.download_audio,
            disabled=True,
        )
        self.down_video = ElevatedButton(
            text="Descargar solo video",
            icon=icons.DOWNLOAD,
            on_click=self.download_video,
            disabled=True,
        )
        self.status = Text("[Null]")
        self.progress = ProgressBar(value=100)

        self.page.add(
            Column(
                [
                    Row([self.url, self.search]),
                    Row([self.ring, self.title]),
                    self.videos,
                    self.audios,
                    self.down,
                    self.down_video,
                    self.down_audio,
                    self.status,
                    self.progress,
                ]
            )
        )


aplicacion()

# ffprobe -v error -select_streams v:0 -count_packets   -show_entries stream=nb_read_packets -of csv=p=0 '.\MURDER DRONES - Episode 7： Mass Destruction [EOqw86OGIB0].webm'
