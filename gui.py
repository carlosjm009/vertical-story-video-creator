"""
gui.py
Interfaz gráfica simple para Vertical Story Video Creator.
Usa Tkinter (viene con Python, sin dependencias extra).
"""

import json
import os
import shutil
import subprocess
import sys
import threading
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import messagebox, scrolledtext, ttk

# Asegurar que el directorio raíz esté en el path
sys.path.insert(0, str(Path(__file__).resolve().parent))

from config import (
    ARCHIVE_USED_FILES,
    AUDIO_DIR,
    BASE_DIR,
    GAMEPLAY_DIR,
    LOG_DIR,
    OUTPUT_DIR,
    PIPELINE_LOCK_FILE,
    PUBLISH_PLATFORM,
    STATUS_FILE,
    STORIES_DIR,
    subprocess_environment,
    TTS_PITCH,
    TTS_RATE,
    TTS_VOICE,
    USED_DIR,
    USED_GAMEPLAY_DIR,
    USED_POSTS_FILE,
    USED_STORIES_DIR,
    VIDEO_TITLE_TEMPLATE,
    save_env_config,
)
from modules.cleanup import (
    USED_DIR_NAME,
    empty_used_folder,
    human_size,
    list_final_videos,
    mark_outputs_as_used,
    used_breakdown,
    used_summary,
)
from modules.pipeline_lock import EXIT_BUSY, describe_holder, is_busy
from modules.story_loader import _parse_story_file

# Marcas que main.py escribe en el log -> porcentaje de la barra de progreso
PROGRESS_MARKERS = (
    ("[1/5]", 10),
    ("[2/5]", 25),
    ("[3/5]", 45),
    ("[4/5]", 70),
    ("[5/5]", 85),
    ("Publicando los vídeos", 95),
)


def _safe_filename(title: str) -> str:
    """Convierte un título en un nombre de archivo seguro (sin extensión)."""
    name = "".join(c if c.isalnum() or c in " _-" else "" for c in title)
    name = name.strip().replace(" ", "_")[:80]
    return name or "historia"


# ============================================================
#  VENTANA PRINCIPAL
# ============================================================

class RedditBotGUI:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Vertical Story Video Creator")
        self.root.geometry("900x650")
        self.root.minsize(800, 550)

        # Estado de la ejecución
        self.process_running = False
        self.cancelled = False
        self.process = None

        # --- Barra de menú ---
        menubar = tk.Menu(self.root)
        self.root.config(menu=menubar)

        file_menu = tk.Menu(menubar, tearoff=0)
        file_menu.add_command(label="Salir", command=self.on_closing)
        menubar.add_cascade(label="Archivo", menu=file_menu)

        help_menu = tk.Menu(menubar, tearoff=0)
        help_menu.add_command(label="Acerca de", command=self.show_about)
        menubar.add_cascade(label="Ayuda", menu=help_menu)

        # --- Pestañas ---
        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill="both", expand=True, padx=5, pady=5)

        self.tab_stories = ttk.Frame(self.notebook)
        self.tab_config = ttk.Frame(self.notebook)
        self.tab_run = ttk.Frame(self.notebook)
        self.tab_files = ttk.Frame(self.notebook)

        self.notebook.add(self.tab_stories, text="  📖 Historias  ")
        self.notebook.add(self.tab_config, text="  ⚙️ Configuración  ")
        self.notebook.add(self.tab_run, text="  ▶️ Ejecución  ")
        self.notebook.add(self.tab_files, text="  📁 Archivos  ")

        self.build_stories_tab()
        self.build_config_tab()
        self.build_run_tab()
        self.build_files_tab()

        self.refresh_story_lists()
        self._check_used_on_start()
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)

    # ========================================================
    #  PESTAÑA: HISTORIAS
    # ========================================================

    def build_stories_tab(self):
        btn_frame = ttk.Frame(self.tab_stories)
        btn_frame.pack(fill="x", pady=(10, 5), padx=10)

        ttk.Button(btn_frame, text="➕ Nueva historia", command=self.new_story).pack(side="left", padx=2)
        ttk.Button(btn_frame, text="✏️ Editar seleccionada", command=self.edit_story).pack(side="left", padx=2)
        ttk.Button(btn_frame, text="🗑️ Eliminar seleccionada", command=self.delete_story).pack(side="left", padx=2)
        ttk.Button(btn_frame, text="🔄 Recargar", command=self.refresh_story_lists).pack(side="right", padx=2)

        paned = ttk.PanedWindow(self.tab_stories, orient="horizontal")
        paned.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        # --- Lista de pendientes ---
        pending_frame = ttk.LabelFrame(paned, text="📥 Pendientes")
        self.pending_listbox = tk.Listbox(pending_frame, font=("Consolas", 10), exportselection=False)
        scroll_p = ttk.Scrollbar(pending_frame, orient="vertical", command=self.pending_listbox.yview)
        scroll_p.pack(side="right", fill="y")
        self.pending_listbox.pack(fill="both", expand=True, padx=5, pady=5)
        self.pending_listbox.config(yscrollcommand=scroll_p.set)
        self.pending_listbox.bind("<Double-Button-1>", lambda e: self.edit_story())
        paned.add(pending_frame, weight=1)

        # --- Lista de usadas ---
        used_frame = ttk.LabelFrame(paned, text="✅ Usadas")
        self.used_listbox = tk.Listbox(used_frame, font=("Consolas", 10), fg="gray", exportselection=False)
        scroll_u = ttk.Scrollbar(used_frame, orient="vertical", command=self.used_listbox.yview)
        scroll_u.pack(side="right", fill="y")
        self.used_listbox.pack(fill="both", expand=True, padx=5, pady=5)
        self.used_listbox.config(yscrollcommand=scroll_u.set)
        paned.add(used_frame, weight=1)

        # Cada lista deselecciona a la otra, para que "Editar/Eliminar" actúen sobre lo último pulsado
        self.pending_listbox.bind("<<ListboxSelect>>", lambda e: self.used_listbox.selection_clear(0, tk.END))
        self.used_listbox.bind("<<ListboxSelect>>", lambda e: self.pending_listbox.selection_clear(0, tk.END))

        ttk.Button(
            self.tab_stories,
            text="⬆️ Mover a pendientes (reprocesar)",
            command=self.restore_story,
        ).pack(pady=(0, 10))

    def refresh_story_lists(self):
        """Actualiza ambas listas de historias."""
        self.pending_listbox.delete(0, tk.END)
        self.used_listbox.delete(0, tk.END)

        if STORIES_DIR.exists():
            for f in sorted(STORIES_DIR.glob("*.txt"), key=lambda p: p.name.lower()):
                self.pending_listbox.insert(tk.END, f.name)
        if USED_STORIES_DIR.exists():
            for f in sorted(USED_STORIES_DIR.glob("*.txt"), key=lambda p: p.name.lower()):
                self.used_listbox.insert(tk.END, f.name)

        if self.pending_listbox.size() == 0:
            self.pending_listbox.insert(tk.END, "(No hay historias pendientes)")
        if self.used_listbox.size() == 0:
            self.used_listbox.insert(tk.END, "(No hay historias usadas)")

    @staticmethod
    def _selected_story(listbox, folder: Path) -> Path | None:
        """Ruta del archivo seleccionado en `listbox` (que muestra los archivos de `folder`), o None."""
        sel = listbox.curselection()
        if not sel:
            return None
        path = folder / listbox.get(sel[0])
        return path if path.is_file() else None

    def _current_story(self) -> Path | None:
        """Historia seleccionada en cualquiera de las dos listas (avisa si no hay ninguna)."""
        path = (
            self._selected_story(self.pending_listbox, STORIES_DIR)
            or self._selected_story(self.used_listbox, USED_STORIES_DIR)
        )
        if path is None:
            messagebox.showwarning("Seleccionar", "Selecciona una historia de la lista.")
        return path

    def new_story(self):
        editor = StoryEditor(self.root, mode="new")
        self.root.wait_window(editor.window)
        self.refresh_story_lists()

    def edit_story(self):
        path = self._current_story()
        if path is None:
            return
        editor = StoryEditor(self.root, mode="edit", filepath=path)
        self.root.wait_window(editor.window)
        self.refresh_story_lists()

    def delete_story(self):
        path = self._current_story()
        if path is None:
            return
        if messagebox.askyesno("Confirmar", f"¿Eliminar '{path.name}' definitivamente?"):
            try:
                path.unlink()
            except OSError as e:
                messagebox.showerror("Error", f"No se pudo eliminar el archivo:\n{e}")
            self.refresh_story_lists()

    def restore_story(self):
        """Mueve una historia de usadas a pendientes para reprocesarla."""
        src = self._selected_story(self.used_listbox, USED_STORIES_DIR)
        if src is None:
            messagebox.showwarning("Seleccionar", "Selecciona una historia de la lista de usadas.")
            return

        dst = STORIES_DIR / src.name
        if dst.exists():
            messagebox.showwarning(
                "Ya existe",
                f"Ya hay una historia pendiente llamada '{src.name}'.\n"
                "Renómbrala o elimínala antes de restaurar esta.",
            )
            return

        try:
            shutil.move(str(src), str(dst))
        except OSError as e:
            messagebox.showerror("Error", f"No se pudo mover la historia:\n{e}")
            return

        self._remove_from_used_posts(src.name)
        self.refresh_story_lists()
        messagebox.showinfo("Hecho", f"'{src.name}' movido a pendientes.")

    @staticmethod
    def _remove_from_used_posts(story_filename: str):
        """Quita el ID de la historia del registro data/used_posts.json (solo informativo)."""
        if not USED_POSTS_FILE.exists():
            return
        try:
            data = json.loads(USED_POSTS_FILE.read_text(encoding="utf-8"))
            ids = set(data.get("used_ids", []))
            ids.discard(Path(story_filename).stem)
            data["used_ids"] = sorted(ids)
            USED_POSTS_FILE.write_text(json.dumps(data, indent=4, ensure_ascii=False), encoding="utf-8")
        except Exception:
            pass

    # ========================================================
    #  PESTAÑA: CONFIGURACIÓN
    # ========================================================

    def build_config_tab(self):
        canvas = tk.Canvas(self.tab_config, highlightthickness=0)
        scrollbar = ttk.Scrollbar(self.tab_config, orient="vertical", command=canvas.yview)
        scroll_frame = ttk.Frame(canvas)

        scroll_frame.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=scroll_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)

        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        # La rueda del ratón solo desplaza esta pestaña mientras el puntero está encima
        def _on_mousewheel(event):
            canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

        canvas.bind("<Enter>", lambda e: canvas.bind_all("<MouseWheel>", _on_mousewheel))
        canvas.bind("<Leave>", lambda e: canvas.unbind_all("<MouseWheel>"))

        # --- TTS ---
        tts_frame = ttk.LabelFrame(scroll_frame, text="🗣️ Texto a Voz (TTS)", padding=10)
        tts_frame.pack(fill="x", padx=10, pady=5)

        def _with_current(options, current):
            """Garantiza que el valor actual (p. ej. una voz personalizada del .env) aparece en la lista."""
            return options if current in options else [current] + options

        ttk.Label(tts_frame, text="Voz:").grid(row=0, column=0, sticky="w", pady=2)
        self.tts_voice_var = tk.StringVar(value=TTS_VOICE)
        voice_combo = ttk.Combobox(tts_frame, textvariable=self.tts_voice_var, width=30, state="readonly")
        voice_combo["values"] = _with_current([
            "es-ES-AlvaroNeural", "es-ES-ElviraNeural", "es-MX-DaliaNeural",
            "es-MX-JorgeNeural", "es-AR-ElenaNeural", "es-CL-CatalinaNeural",
        ], TTS_VOICE)
        voice_combo.grid(row=0, column=1, sticky="w", pady=2)

        ttk.Label(tts_frame, text="Velocidad:").grid(row=1, column=0, sticky="w", pady=2)
        self.tts_rate_var = tk.StringVar(value=TTS_RATE)
        rate_combo = ttk.Combobox(tts_frame, textvariable=self.tts_rate_var, width=10, state="readonly")
        rate_combo["values"] = _with_current(["-20%", "-10%", "+0%", "+10%", "+20%"], TTS_RATE)
        rate_combo.grid(row=1, column=1, sticky="w", pady=2)

        ttk.Label(tts_frame, text="Tono:").grid(row=2, column=0, sticky="w", pady=2)
        self.tts_pitch_var = tk.StringVar(value=TTS_PITCH)
        pitch_combo = ttk.Combobox(tts_frame, textvariable=self.tts_pitch_var, width=10, state="readonly")
        pitch_combo["values"] = _with_current(["-20Hz", "-10Hz", "+0Hz", "+10Hz", "+20Hz"], TTS_PITCH)
        pitch_combo.grid(row=2, column=1, sticky="w", pady=2)

        # --- Publicación ---
        pub_frame = ttk.LabelFrame(scroll_frame, text="📤 Publicación", padding=10)
        pub_frame.pack(fill="x", padx=10, pady=5)

        ttk.Label(pub_frame, text="Plataforma:").grid(row=0, column=0, sticky="w", pady=2)
        self.publish_platform_var = tk.StringVar(value=PUBLISH_PLATFORM)
        pub_combo = ttk.Combobox(pub_frame, textvariable=self.publish_platform_var, width=15, state="readonly")
        pub_combo["values"] = ["local", "youtube"]
        pub_combo.grid(row=0, column=1, sticky="w", pady=2)

        ttk.Label(pub_frame, text="Plantilla título:").grid(row=1, column=0, sticky="w", pady=2)
        self.title_template_var = tk.StringVar(value=VIDEO_TITLE_TEMPLATE)
        ttk.Entry(pub_frame, textvariable=self.title_template_var, width=50).grid(row=1, column=1, sticky="w", pady=2)

        ttk.Label(pub_frame, text="Usa {title} como marcador de posición del título de la historia.").grid(
            row=2, column=0, columnspan=2, sticky="w", pady=2
        )

        ttk.Button(
            scroll_frame,
            text="💾 Guardar configuración",
            command=self.save_config,
        ).pack(pady=15)

    def save_config(self):
        """Guarda la configuración en el .env (se aplica en la siguiente ejecución del bot)."""
        template = self.title_template_var.get().strip()
        try:
            template.format(title="x")
        except (KeyError, IndexError, ValueError):
            messagebox.showerror(
                "Plantilla no válida",
                "La plantilla del título solo puede usar {title} como marcador de posición.",
            )
            return
        if not template:
            messagebox.showerror("Plantilla no válida", "La plantilla del título no puede estar vacía.")
            return

        updates = {
            "TTS_VOICE": self.tts_voice_var.get(),
            "TTS_RATE": self.tts_rate_var.get(),
            "TTS_PITCH": self.tts_pitch_var.get(),
            "PUBLISH_PLATFORM": self.publish_platform_var.get(),
            "VIDEO_TITLE_TEMPLATE": template,
        }
        try:
            save_env_config(updates)
            messagebox.showinfo("Guardado", "Configuración guardada correctamente en .env.\nSe aplicará en la próxima ejecución.")
        except Exception as e:
            messagebox.showerror("Error", f"No se pudo guardar: {e}")

    # ========================================================
    #  PESTAÑA: EJECUCIÓN
    # ========================================================

    def build_run_tab(self):
        top_frame = ttk.Frame(self.tab_run)
        top_frame.pack(fill="x", pady=(10, 5), padx=10)

        self.run_btn = ttk.Button(top_frame, text="▶️ Generar vídeo ahora", command=self.run_pipeline)
        self.run_btn.pack(side="left", padx=2)

        self.cancel_btn = ttk.Button(top_frame, text="⏹️ Cancelar", command=self.cancel_pipeline, state="disabled")
        self.cancel_btn.pack(side="left", padx=2)

        self.progress = ttk.Progressbar(top_frame, mode="determinate", value=0)
        self.progress.pack(fill="x", expand=True, side="right", padx=(10, 0))

        self.status_label = ttk.Label(top_frame, text="Estado: Esperando...", foreground="gray")
        self.status_label.pack(side="right", padx=5)

        log_frame = ttk.LabelFrame(self.tab_run, text="📋 Logs en tiempo real")
        log_frame.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        self.log_text = scrolledtext.ScrolledText(
            log_frame,
            font=("Consolas", 9),
            wrap="word",
            state="disabled",
            bg="#1e1e1e",
            fg="#d4d4d4",
            insertbackground="white",
        )
        self.log_text.pack(fill="both", expand=True, padx=5, pady=5)

        self.log_text.tag_config("INFO", foreground="#6a9955")
        self.log_text.tag_config("WARNING", foreground="#ce9178")
        self.log_text.tag_config("ERROR", foreground="#f44747")
        self.log_text.tag_config("DEBUG", foreground="#569cd6")
        self.log_text.tag_config("BOLD", font=("Consolas", 9, "bold"))

    def run_pipeline(self):
        """Lanza main.py en un hilo separado y captura su salida."""
        if self.process_running:
            return

        # Solo puede haber una ejecución a la vez (programador, run.py u otra ventana incluidos)
        if is_busy(PIPELINE_LOCK_FILE):
            messagebox.showwarning(
                "Ejecución en curso",
                f"{describe_holder(PIPELINE_LOCK_FILE)}\n\n"
                "Puede ser el programador u otra ventana. Espera a que termine e inténtalo de nuevo.",
            )
            return

        self.process_running = True
        self.cancelled = False
        self.run_btn.config(state="disabled")
        self.cancel_btn.config(state="normal")
        self.progress["value"] = 0
        self.status_label.config(text="Estado: Ejecutando...", foreground="blue")
        self.log_text.config(state="normal")
        self.log_text.delete(1.0, tk.END)
        self.log_text.config(state="disabled")

        threading.Thread(target=self._run_pipeline_thread, daemon=True).start()

    # Tkinter no es seguro entre hilos: todo cambio de interfaz desde el hilo
    # de ejecución pasa por root.after(0, ...), que lo ejecuta en el hilo principal.
    def _set_status(self, text: str, color: str):
        self.root.after(0, lambda: self.status_label.config(text=text, foreground=color))

    def _run_pipeline_thread(self):
        """Ejecuta main.py en un subproceso y captura stdout/stderr."""
        python_exe = BASE_DIR / ".venv" / "Scripts" / "python.exe"
        if not python_exe.exists():
            python_exe = sys.executable

        env = {
            **subprocess_environment(),
            "PYTHONIOENCODING": "utf-8",
            "PYTHONUNBUFFERED": "1",
        }

        try:
            self.process = subprocess.Popen(
                [str(python_exe), str(BASE_DIR / "main.py")],
                cwd=str(BASE_DIR),
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                bufsize=1,
                env=env,
            )

            for line in self.process.stdout:
                self._append_log(line.rstrip())
                self._update_progress_from_log(line)

            returncode = self.process.wait()

            if self.cancelled:
                pass  # El estado "Cancelado" ya lo dejó cancel_pipeline()
            elif returncode == 0:
                self._append_log("✅ Pipeline completado con éxito.")
                self._set_progress(100)
                self._set_status("Estado: Completado ✅", "green")
            elif returncode == EXIT_BUSY:
                # Otro proceso tomó el candado justo después de la comprobación de run_pipeline()
                self._append_log("⏸️ No se inició: ya hay otra ejecución en curso (programador u otra ventana).")
                self._set_status("Estado: Ocupado ⏸️", "orange")
            else:
                self._append_log(f"❌ Pipeline terminó con código de error {returncode}. Revisa los mensajes anteriores.")
                self._set_status("Estado: Falló ❌", "red")

            # Aviso de cuánto ocupa usadas/ después del ciclo (main.py movió lo usado al terminar)
            try:
                summary = used_summary(USED_DIR)
                if summary.files:
                    self._append_log(f"📦 {USED_DIR_NAME}/: {summary.files} archivo(s), {human_size(summary.size)} en total.")
            except Exception:
                pass

        except Exception as e:
            self._append_log(f"❌ Error al ejecutar el pipeline: {e}")
            self._set_status("Estado: Error ❌", "red")
        finally:
            self.process_running = False
            self.root.after(0, self._reset_ui)
            self.root.after(0, self.refresh_story_lists)  # La historia usada pasa de pendientes a usadas
            self.root.after(0, self._refresh_used_summary)
            self.root.after(0, self._refresh_final_videos)

    def _append_log(self, text: str):
        """Añade una línea al log con colores según el nivel."""
        def do_append():
            self.log_text.config(state="normal")
            tag = None
            if text.startswith("202"):  # Línea de log con timestamp
                if "[ERROR]" in text:
                    tag = "ERROR"
                elif "[WARNING]" in text or "[WARN]" in text:
                    tag = "WARNING"
                elif "[INFO]" in text:
                    tag = "INFO"
                elif "[DEBUG]" in text:
                    tag = "DEBUG"
            elif text.startswith("✅") or text.startswith("🎬"):
                tag = "BOLD"

            if tag:
                self.log_text.insert(tk.END, text + "\n", tag)
            else:
                self.log_text.insert(tk.END, text + "\n")

            self.log_text.see(tk.END)
            self.log_text.config(state="disabled")

        self.root.after(0, do_append)

    def _update_progress_from_log(self, line: str):
        """Actualiza la barra de progreso según la fase que aparece en el log."""
        for marker, value in PROGRESS_MARKERS:
            if marker in line:
                self._set_progress(value)
                break

    def _set_progress(self, value: int):
        self.root.after(0, lambda: self.progress.configure(value=value))

    def _reset_ui(self):
        self.run_btn.config(state="normal")
        self.cancel_btn.config(state="disabled")

    def cancel_pipeline(self):
        if not (self.process and self.process_running):
            return
        self.cancelled = True
        try:
            if os.name == "nt":
                # /T mata también los procesos hijos (ffmpeg, etc.), no solo Python
                subprocess.run(
                    ["taskkill", "/PID", str(self.process.pid), "/T", "/F"],
                    capture_output=True,
                )
            else:
                self.process.terminate()
        except Exception:
            try:
                self.process.kill()
            except Exception:
                pass

        # Un proceso terminado a la fuerza no puede actualizar run_status.json: lo hacemos aquí
        try:
            STATUS_FILE.write_text(
                json.dumps({
                    "status": "cancelled",
                    "stage": "cancelled",
                    "message": "Cancelado por el usuario desde la interfaz.",
                    "progress": None,
                    "updated_at": datetime.now().isoformat(timespec="seconds"),
                }, indent=4, ensure_ascii=False),
                encoding="utf-8",
            )
        except OSError:
            pass

        self._append_log("⏹️ Pipeline cancelado por el usuario.")
        self.status_label.config(text="Estado: Cancelado ⏹️", foreground="orange")

    # ========================================================
    #  PESTAÑA: ARCHIVOS
    # ========================================================

    def build_files_tab(self):
        canvas = tk.Canvas(self.tab_files, highlightthickness=0)
        scrollbar = ttk.Scrollbar(self.tab_files, orient="vertical", command=canvas.yview)
        frame = ttk.Frame(canvas)
        frame_id = canvas.create_window((0, 0), window=frame, anchor="nw")

        frame.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>", lambda e: canvas.itemconfigure(frame_id, width=e.width))
        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        def _on_mousewheel(event):
            canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

        canvas.bind("<Enter>", lambda e: canvas.bind_all("<MouseWheel>", _on_mousewheel))
        canvas.bind("<Leave>", lambda e: canvas.unbind_all("<MouseWheel>"))

        content = ttk.Frame(frame)
        content.pack(fill="both", expand=True, padx=10, pady=10)

        ttk.Label(content, text="Accesos rápidos a carpetas del proyecto:", font=("Segoe UI", 11)).pack(
            anchor="w", pady=(0, 10)
        )

        folders = [
            ("📖 Historias pendientes", STORIES_DIR),
            ("✅ Historias usadas", USED_STORIES_DIR),
            ("🎬 Gameplays", GAMEPLAY_DIR),
            ("🎥 Vídeos generados (output)", OUTPUT_DIR),
            ("🔊 Audios generados", AUDIO_DIR),
            ("📦 Archivos archivados (usadas)", USED_DIR),
            ("📦 Gameplays usados", USED_GAMEPLAY_DIR),
            ("📋 Logs", LOG_DIR),
            ("📁 Raíz del proyecto", BASE_DIR),
        ]

        for label, path in folders:
            row = ttk.Frame(content)
            row.pack(fill="x", pady=2)

            ttk.Label(row, text=label, width=30, anchor="w").pack(side="left")
            ttk.Label(row, text=str(path), foreground="gray", wraplength=400, anchor="w").pack(
                side="left", fill="x", expand=True, padx=5
            )
            ttk.Button(
                row,
                text="📂 Abrir",
                command=lambda p=path: self.open_folder(p),
                width=8,
            ).pack(side="right")

        # --- Carpeta usadas (lo que el ciclo movió para que el usuario decida cuándo borrar) ---
        used_label_frame = ttk.LabelFrame(content, text=f"📦 Carpeta usadas (assets/{USED_DIR_NAME}/)", padding=10)
        used_label_frame.pack(fill="x", padx=10, pady=(15, 5))

        self.used_summary_var = tk.StringVar(value="Cargando...")
        ttk.Label(used_label_frame, textvariable=self.used_summary_var, font=("Consolas", 10)).pack(
            anchor="w", pady=(0, 5)
        )

        used_btns = ttk.Frame(used_label_frame)
        used_btns.pack(fill="x", pady=(0, 5))
        ttk.Button(used_btns, text="🔄 Refrescar", command=self._refresh_used_summary).pack(side="left", padx=2)
        ttk.Button(
            used_btns,
            text=f"🗑️ Vaciar {USED_DIR_NAME}/ (borra todo)",
            command=self._empty_used_folder,
        ).pack(side="left", padx=2)

        self.used_breakdown_text = tk.Text(
            used_label_frame, height=6, font=("Consolas", 9), wrap="word", state="disabled"
        )
        self.used_breakdown_text.pack(fill="x", padx=2, pady=(0, 5))

        # --- Vídeos finales para marcar como subidos ---
        videos_label_frame = ttk.LabelFrame(content, text="🎬 Vídeos finales (marcar como subidos)", padding=10)
        videos_label_frame.pack(fill="both", expand=True, padx=10, pady=(5, 10))

        ttk.Label(
            videos_label_frame,
            text="Selecciona los vídeos de output/ que ya has subido para moverlos a usadas/videos/ (no se borran solos).",
        ).pack(anchor="w")

        videos_list_frame = ttk.Frame(videos_label_frame)
        videos_list_frame.pack(fill="both", expand=True, padx=5, pady=5)

        self.videos_listbox = tk.Listbox(
            videos_list_frame,
            font=("Consolas", 10),
            exportselection=False,
            height=8,
            selectmode=tk.EXTENDED,
        )
        scroll_v = ttk.Scrollbar(videos_list_frame, orient="vertical", command=self.videos_listbox.yview)
        scroll_v.pack(side="right", fill="y")
        self.videos_listbox.pack(fill="both", expand=True, padx=5, pady=5)
        self.videos_listbox.config(yscrollcommand=scroll_v.set)

        videos_btns = ttk.Frame(videos_label_frame)
        videos_btns.pack(fill="x", pady=(5, 0))
        ttk.Button(videos_btns, text="🔄 Refrescar lista", command=self._refresh_final_videos).pack(side="left", padx=2)
        ttk.Button(
            videos_btns,
            text="✅ Marcar seleccionados como subidos",
            command=self._mark_video_as_used,
        ).pack(side="left", padx=2)

        self._refresh_used_summary()
        self._refresh_final_videos()

    def open_folder(self, path: Path):
        """Abre la carpeta en el explorador de archivos."""
        if path.exists():
            os.startfile(str(path))
        else:
            messagebox.showerror("Error", f"La carpeta no existe:\n{path}")

    # ------------------------------------------------------------
    #  CARPETA USADAS (aviso al abrir, resumen y vaciado)
    # ------------------------------------------------------------

    def _check_used_on_start(self):
        """Aviso al abrir si ya hay cosas en usadas/ que ocupan espacio."""
        if not ARCHIVE_USED_FILES:
            return
        try:
            summary = used_summary(USED_DIR)
        except Exception:
            return
        if summary.files == 0:
            return
        breakdown = "\n".join(
            f"  • {label}: {sub.files} archivo(s), {human_size(sub.size)}"
            for label, sub in used_breakdown(USED_DIR)
        )
        msg = (
            f"La carpeta usadas/ ya contiene {summary.files} archivo(s) "
            f"({human_size(summary.size)}) que ocupan espacio en disco:\n\n{breakdown}\n\n"
            "Puedes revisarlas y borrarlas desde la pestaña 📁 Archivos cuando quieras."
        )
        result = messagebox.askquestion(
            "Carpeta usadas", msg + "\n\n¿Vaciar usadas/ ahora?", icon="warning", default="no"
        )
        if result == "yes":
            self._empty_used_folder()

    def _refresh_used_summary(self):
        """Actualiza el resumen de cuánto ocupa usadas/."""
        if not USED_DIR.is_dir():
            self.used_summary_var.set(f"{USED_DIR_NAME}/ no existe todavía.")
            self._set_used_breakdown("")
            return
        summary = used_summary(USED_DIR)
        if summary.files == 0:
            self.used_summary_var.set(f"{USED_DIR_NAME}/ está vacía.")
            self._set_used_breakdown("")
        else:
            self.used_summary_var.set(
                f"{USED_DIR_NAME}/: {summary.files} archivo(s), {human_size(summary.size)} en total."
            )
            parts = [
                f"  • {label}: {sub.files} archivo(s), {human_size(sub.size)}"
                for label, sub in used_breakdown(USED_DIR)
            ]
            self._set_used_breakdown("\n".join(parts))

    def _set_used_breakdown(self, text: str):
        self.used_breakdown_text.config(state="normal")
        self.used_breakdown_text.delete("1.0", tk.END)
        self.used_breakdown_text.insert("1.0", text)
        self.used_breakdown_text.config(state="disabled")

    def _empty_used_folder(self):
        """Borra definitivamente todo lo de usadas/ tras confirmar."""
        if not USED_DIR.is_dir() or used_summary(USED_DIR).files == 0:
            messagebox.showinfo("Vaciar usadas", "No hay nada que borrar en usadas/.")
            return
        total = human_size(used_summary(USED_DIR).size)
        if not messagebox.askyesno(
            "Confirmar",
            f"¿Borrar DEFINITIVAMENTE todo lo que hay en usadas/ ({total})?\n\n"
            "Esta acción no se puede deshacer.",
        ):
            return
        try:
            report = empty_used_folder(USED_DIR)
            messagebox.showinfo("Hecho", report.summary())
            self._refresh_used_summary()
        except Exception as e:
            messagebox.showerror("Error", f"No se pudo vaciar usadas/: {e}")

    # ------------------------------------------------------------
    #  VÍDEOS FINALES (marcar como subidos)
    # ------------------------------------------------------------

    def _refresh_final_videos(self):
        """Lista los .mp4 finales de output/ (no maestros) para marcar como subidos."""
        # Con la lista desactivada, Tk ignora delete() e insert(): hay que activarla antes de vaciarla
        # para que no quede el aviso de "no hay vídeos" desplazando los índices.
        self.videos_listbox.config(state="normal")
        self.videos_listbox.delete(0, tk.END)
        try:
            videos = list_final_videos(OUTPUT_DIR)
        except Exception:
            videos = []
        if not videos:
            self.videos_listbox.insert(tk.END, "(No hay vídeos finales en output/)")
            self.videos_listbox.config(state="disabled")
            self.final_videos = []
            return
        self.videos_listbox.config(state="normal")
        self.final_videos = videos
        for v in videos:
            try:
                size = human_size(v.stat().st_size)
            except OSError:
                size = "?"
            self.videos_listbox.insert(tk.END, f"{v.name}  ({size})")

    def _mark_video_as_used(self):
        """Mueve los vídeos seleccionados de output/ a usadas/videos/."""
        sel = self.videos_listbox.curselection()
        if not sel or not hasattr(self, "final_videos"):
            messagebox.showwarning("Seleccionar", "Selecciona un vídeo de la lista.")
            return
        videos = [self.final_videos[idx] for idx in sel if idx < len(self.final_videos)]
        if not videos:
            messagebox.showwarning("Seleccionar", "Selecciona vídeos válidos de la lista.")
            return

        names = "\n".join(f"  • {video.name}" for video in videos)
        if not messagebox.askyesno(
            "Confirmar",
            f"¿Marcar {len(videos)} vídeo(s) como subidos?\n\n{names}\n\nSe moverán a usadas/videos/.",
        ):
            return
        try:
            report = mark_outputs_as_used(videos, OUTPUT_DIR, USED_DIR)
            if report.errors:
                messagebox.showerror("Error", "\n".join(report.errors))
            else:
                messagebox.showinfo(
                    "Hecho",
                    f"{len(report.moved)} vídeo(s) movido(s) a usadas/videos/.",
                )
            self._refresh_final_videos()
            self._refresh_used_summary()
        except Exception as e:
            messagebox.showerror("Error", f"No se pudieron mover los vídeos: {e}")

    # ========================================================
    #  MÉTODOS AUXILIARES
    # ========================================================

    def show_about(self):
        messagebox.showinfo(
            "Acerca de",
            "Vertical Story Video Creator\n\n"
            "Genera vídeos verticales estilo TikTok/Shorts\n"
            "con historias narradas y gameplay de fondo.\n\n"
            "Versión 1.0\n"
            "Copyright (C) 2026 Carlos Jiménez Martín\n"
            "Licencia MIT (ver el archivo LICENSE).",
        )

    def on_closing(self):
        if self.process_running:
            if not messagebox.askyesno("Confirmar", "Hay un pipeline en ejecución. ¿Detenerlo y salir?"):
                return
            self.cancel_pipeline()
        self.root.destroy()


# ============================================================
#  VENTANA EDITOR DE HISTORIAS
# ============================================================

class StoryEditor:
    def __init__(self, parent, mode="new", filepath: Path = None):
        self.parent = parent
        self.mode = mode
        self.filepath = filepath

        self.window = tk.Toplevel(parent)
        self.window.title("Editar historia" if mode == "edit" else "Nueva historia")
        self.window.geometry("600x500")
        self.window.minsize(400, 300)
        self.window.transient(parent)
        self.window.grab_set()

        ttk.Label(self.window, text="Título:").pack(anchor="w", padx=10, pady=(10, 2))
        self.title_entry = ttk.Entry(self.window, font=("Segoe UI", 11))
        self.title_entry.pack(fill="x", padx=10, pady=(0, 5))

        ttk.Label(self.window, text="Cuerpo de la historia:").pack(anchor="w", padx=10, pady=(5, 2))
        self.body_text = scrolledtext.ScrolledText(self.window, font=("Segoe UI", 10), wrap="word", height=15)
        self.body_text.pack(fill="both", expand=True, padx=10, pady=(0, 5))

        btn_frame = ttk.Frame(self.window)
        btn_frame.pack(fill="x", padx=10, pady=(0, 10))
        ttk.Button(btn_frame, text="💾 Guardar", command=self.save).pack(side="left", padx=2)
        ttk.Button(btn_frame, text="❌ Cancelar", command=self.window.destroy).pack(side="left", padx=2)

        if mode == "edit" and filepath and filepath.exists():
            self.load_content(filepath)

    def load_content(self, path: Path):
        """Carga un .txt en el editor con el mismo criterio que usa el pipeline (título + cuerpo)."""
        try:
            parsed = _parse_story_file(path)
        except Exception as e:
            messagebox.showerror("Error", f"No se pudo leer '{path.name}':\n{e}", parent=self.window)
            return
        self.title_entry.delete(0, tk.END)
        self.title_entry.insert(0, parsed["title"])
        self.body_text.delete(1.0, tk.END)
        self.body_text.insert(1.0, parsed["body"])

    def save(self):
        """Guarda el contenido como .txt (título + línea en blanco + cuerpo)."""
        title = self.title_entry.get().strip()
        body = self.body_text.get(1.0, tk.END).strip()

        if not title:
            messagebox.showwarning("Validación", "El título no puede estar vacío.", parent=self.window)
            return
        if not body:
            messagebox.showwarning("Validación", "El cuerpo de la historia no puede estar vacío.", parent=self.window)
            return

        if self.mode == "new":
            # Nombre de archivo a partir del título, sin pisar ninguna historia existente
            safe_name = _safe_filename(title)
            counter = 0
            filename = f"{safe_name}.txt"
            while (STORIES_DIR / filename).exists():
                counter += 1
                filename = f"{safe_name}_{counter}.txt"
            self.filepath = STORIES_DIR / filename
        # En modo edición NO se renombra el archivo: el nombre decide el orden de
        # procesamiento (alfabético), p. ej. "...parte 1" antes que "...parte 2".

        try:
            self.filepath.write_text(f"{title}\n\n{body}\n", encoding="utf-8")
        except OSError as e:
            messagebox.showerror("Error", f"No se pudo guardar la historia:\n{e}", parent=self.window)
            return

        messagebox.showinfo("Guardado", f"Historia guardada:\n{self.filepath.name}", parent=self.window)
        self.window.destroy()


# ============================================================
#  PUNTO DE ENTRADA
# ============================================================

def main():
    root = tk.Tk()
    RedditBotGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()
