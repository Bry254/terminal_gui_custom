import terminal_gui
import subprocess
import threading
import yt_dlp
import shlex
import os
import re

class aplicacion:
    def __init__(self):
        self.windows = terminal_gui.Gui()
        self.page = False
        self.main()

    def buscar(self):
        self.ring.visible = True
        threading.Thread(target=self.ring.mainloop).start()
        self.title.text = "Obteniendo informacion . . ."
        self.windows.refresh()
        self.videos.opciones, self.audios.opciones = [], []
        self.block(True)
        with yt_dlp.YoutubeDL() as yld:
            info = yld.extract_info(self.url.text, download=False)
            self.title.text = info["title"]
            for i in yld.sanitize_info(info)["formats"]:
                if "audio" in i["format"]:
                    self.audios.opciones.append(i["format"])
                else:
                    self.videos.opciones.append(i["format"])
        self.audios.update_menu()
        self.videos.update_menu()
        self.ring.stop()
        self.ring.visible = False
        self.windows.refresh()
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
            #shlex.split(f'ffmpeg -i "{input_file}" "{output_file}"'),
            shlex.split(f'ffmpeg -i "{input_file}" -c:v h264_nvenc "{output_file}"'),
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
                    if len(frame.split("=")) > 1:
                        timer = frame.split("=")[2].replace(" bitrate", "").split(":")
                        try:
                            actual = (
                                float(timer[0] or 0) * 3600
                                + float(timer[1]) * 60
                                + float(timer[2])
                            )
                            self.progress.set_value(round(actual / total, 2))
                        except Exception as e:
                            self.progress.set_value(100)
                        self.status.text = (
                            f"[Convirtiendo a {tipo}] {int(self.progress.value*100)}%"
                        )
                else:
                    self.progress.set_value(100)
                    self.status.text = f"[Convirtiendo a {tipo}]..."
            self.windows.refresh()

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
                #f'ffmpeg -i "{video_file}" -i "{audio_file}" -c:v libx264 -c:a libmp3lame "{output_file}"'
                f'ffmpeg -i "{video_file}" -i "{audio_file}" -c:v h264_nvenc -c:a aac -preset fast -shortest "{output_file}"'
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
                    self.progress.set_value(
                        int(int(frame.split("fps")[0]) / self.tot_n_frames * 100)
                    )
                    self.status.text = (
                        f"[Combinando audio y video] {int(self.progress.value)}%"
                    )
            self.windows.refresh()

        # if process.returncode != 0:
        # self.alert("Error", f"Código de error: {process.returncode}")

    def my_hook(self, d):
        self.filename = d["filename"]
        if d["status"] == "downloading":
            byte = 0
            for i in d:
                if "_percent_str" in i:
                    percentage_string = re.sub(r"\x1b\[[0-9;]*m", "", d[i])
                    byte = float(percentage_string.strip("%"))
            if int(byte) > 0:
                self.status.text = f"[Descargando] {byte}%"
                self.progress.set_value(int(byte))
            else:
                self.progress.set_value(100)
        else:
            self.progress.set_value(100)
        self.windows.refresh()

    def progress_end(self):
        self.progress.set_value(100)
        self.windows.refresh()

    def progress_start(self):
        self.progress.set_value(0)
        self.windows.refresh()

    def download_default(self, format: str, status: str) -> str:
        self.change_status(status)
        with yt_dlp.YoutubeDL(
            {"format": format, "progress_hooks": [self.my_hook]}
        ) as ydl:
            ydl.download(self.url.text)
        self.change_status("Null")
        return self.filename

    def download_video(self):
        self.block(True)
        self.download_default(
            self.videos.opciones[self.videos.id].split(" ")[0], "Dscargando Video"
        )
        self.progress_start()
        self.change_status("Convirtiendo a mp4")
        self.ffmpeg(self.filename, self.filename + ".mp4")
        os.remove(self.filename)
        self.progress_end()
        self.change_status("Terminado")
        self.block(False)

    def download_audio(self):
        self.block(True)
        self.download_default(
            self.audios.opciones[self.audios.id].split(" ")[0], "Descargando Audio"
        )
        self.progress_start()
        self.change_status("Convirtiendo a mp3")
        self.ffmpeg(self.filename, self.filename + ".mp3")
        os.remove(self.filename)
        self.progress_end()
        self.change_status("Terminado")
        self.block(False)

    def download_stream(self):
        self.block(True)
        name1 = self.download_default(
            self.videos.opciones[self.videos.id].split(" ")[0], "Descargando audio"
        )
        name2 = self.download_default(
            self.audios.opciones[self.audios.id].split(" ")[0], "Descargando video"
        )
        self.change_status("Combinando audio y video")
        self.combine_mp3_4(name1, name2, name1 + "_stream.mp4")
        os.remove(name1)
        os.remove(name2)
        self.change_status("Descarga Terminada")
        self.block(False)

    def change_status(self, text: str):
        self.status.text = f"[{text}]"
        self.windows.refresh()

    def page_add(self, *args):
        for i in args:
            self.windows.add(i)

    def block(self, booleano=False):
        self.search.disabled = booleano
        self.url.disabled = booleano
        self.videos.disabled = booleano
        self.audios.disabled = booleano
        self.boton.disabled = booleano
        self.down_audio.disabled = booleano
        self.down_video.disabled = booleano

    def main(self):

        self.windows.add(terminal_gui.Text(6, 1, "Descargador de Videos"))

        self.search = terminal_gui.Boton(
            2, 3, "Buscar", lambda gui: threading.Thread(target=self.buscar).start()
        )
        self.url = terminal_gui.Input_text(12, 3, 20)
        self.windows.add(terminal_gui.Rectangle(12, 3, 20, 1))

        self.ring = terminal_gui.Spinner(4, 1, 0.2)
        self.title = terminal_gui.Text(4, 5, "TITULO DEL VIDEO - - -")

        self.videos = terminal_gui.Toggle(2, 6, ["Videos"])
        self.audios = terminal_gui.Toggle(2, 7, ["Audios"])

        self.boton = terminal_gui.Boton(
            4,
            9,
            "Descargar video y audio",
            lambda gui: threading.Thread(target=self.download_stream).start(),
        )

        self.down_audio = terminal_gui.Boton(
            4,
            11,
            "Solo Audio",
            lambda gui: threading.Thread(target=self.download_audio).start(),
        )
        self.down_video = terminal_gui.Boton(
            17,
            11,
            "Solo Video",
            lambda gui: threading.Thread(target=self.download_video).start(),
        )

        self.status = terminal_gui.Text(2, 13, "[Null]")
        self.progress = terminal_gui.ProgressBar(2, 14, 20, 100)

        self.page_add(
            self.search,
            self.url,
            self.ring,
            self.title,
            self.videos,
            self.audios,
            self.boton,
            self.down_audio,
            self.down_video,
            self.status,
            self.progress,
        )
        self.windows.mainloop()


aplicacion()

# ffprobe -v error -select_streams v:0 -count_packets   -show_entries stream=nb_read_packets -of csv=p=0 '.\MURDER DRONES - Episode 7： Mass Destruction [EOqw86OGIB0].webm'
