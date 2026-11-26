import imaplib
import poplib
import email
import json
import os
import re
import socket
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

try:
    import socks
except ImportError:
    socks = None

SERVEURS_IMAP_CONNUS = {
    "Gmail (imap.gmail.com)": "imap.gmail.com",
    "Outlook / Hotmail / Live (imap-mail.outlook.com)": "imap-mail.outlook.com",
    "Yahoo Mail (imap.mail.yahoo.com)": "imap.mail.yahoo.com",
    "Orange / Wanadoo (imap.orange.fr)": "imap.orange.fr",
    "SFR / Neuf / Club-Internet (imap.sfr.fr)": "imap.sfr.fr",
    "Free (imap.free.fr)": "imap.free.fr",
    "La Poste (imap.laposte.net)": "imap.laposte.net",
    "iCloud (imap.mail.me.com)": "imap.mail.me.com",
    "GMX (imap.gmx.com)": "imap.gmx.com",
    "OVH (ssl0.ovh.net)": "ssl0.ovh.net",
}

SERVEURS_POP3_CONNUS = {
    "Gmail (pop.gmail.com)": "pop.gmail.com",
    "Outlook / Hotmail / Live (pop-mail.outlook.com)": "pop-mail.outlook.com",
    "Yahoo Mail (pop.mail.yahoo.com)": "pop.mail.yahoo.com",
    "Orange / Wanadoo (pop.orange.fr)": "pop.orange.fr",
    "SFR / Neuf / Club-Internet (pop.sfr.fr)": "pop.sfr.fr",
    "Free (pop.free.fr)": "pop.free.fr",
    "La Poste (pop.laposte.net)": "pop.laposte.net",
    "iCloud (imap.mail.me.com)": "imap.mail.me.com",
    "GMX (pop.gmx.com)": "pop.gmx.com",
}

DOMAINES_IMAP_DEFAUT = {
    "gmail.com": "imap.gmail.com",
    "hotmail.com": "imap-mail.outlook.com",
    "outlook.com": "imap-mail.outlook.com",
    "live.com": "imap-mail.outlook.com",
    "yahoo.com": "imap.mail.yahoo.com",
    "yahoo.fr": "imap.mail.yahoo.com",
    "orange.fr": "imap.orange.fr",
    "wanadoo.fr": "imap.orange.fr",
    "sfr.fr": "imap.sfr.fr",
    "neuf.fr": "imap.sfr.fr",
    "free.fr": "imap.free.fr",
    "laposte.net": "imap.laposte.net",
    "icloud.com": "imap.mail.me.com",
}

DOMAINES_POP3_DEFAUT = {
    "gmail.com": "pop.gmail.com",
    "hotmail.com": "pop-mail.outlook.com",
    "outlook.com": "pop-mail.outlook.com",
    "live.com": "pop-mail.outlook.com",
    "yahoo.com": "pop.mail.yahoo.com",
    "yahoo.fr": "pop.mail.yahoo.com",
    "orange.fr": "pop.orange.fr",
    "wanadoo.fr": "pop.orange.fr",
    "sfr.fr": "pop.sfr.fr",
    "neuf.fr": "pop.sfr.fr",
    "free.fr": "pop.free.fr",
    "laposte.net": "pop.laposte.net",
    "icloud.com": "imap.mail.me.com",
}

CONFIG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "window_config.json")


class ApplicationMail(tk.Tk):
    def __init__(self):
        super().__init__()

        self.title("Téléchargeur de pièces jointes (Version Optimisée & Avancée)")
        self.minsize(540, 650)
        self.resizable(True, True)
        self.load_window_geometry()

        self.accounts_list = []
        self.setup_ui()
        self.protocol("WM_DELETE_WINDOW", self.on_close)

    def load_window_geometry(self):
        default_geometry = "620x860"
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                geom = data.get("geometry", default_geometry)
                # Vérifie que la fenêtre ne démarre pas hors de l'écran
                match = re.match(r"^(\d+)x(\d+)\+(-?\d+)\+(-?\d+)$", geom)
                if match:
                    w, h, x, y = map(int, match.groups())
                    screen_w = self.winfo_screenwidth()
                    screen_h = self.winfo_screenheight()
                    if 0 <= x < screen_w - 100 and 0 <= y < screen_h - 100:
                        self.geometry(geom)
                        return
                    self.geometry(f"{w}x{h}")
                    return
                self.geometry(geom)
                return
            except Exception:
                pass
        self.geometry(default_geometry)

    def save_window_geometry(self):
        try:
            with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump({"geometry": self.geometry()}, f, indent=2)
        except Exception:
            pass

    def on_close(self):
        self.save_window_geometry()
        self.destroy()

    def setup_ui(self):
        padding = {"padx": 10, "pady": 4}

        frame_file = ttk.LabelFrame(self, text=" Fichier de comptes (Séparateur : , ; | tab :) ")
        frame_file.pack(fill="x", **padding)

        self.lbl_file_path = ttk.Label(frame_file, text="Aucun fichier sélectionné", foreground="gray")
        self.lbl_file_path.pack(side="left", fill="x", expand=True, **padding)

        btn_browse_file = ttk.Button(frame_file, text="Parcourir...", command=self.select_account_file)
        btn_browse_file.pack(side="right", **padding)

        frame_options = ttk.LabelFrame(self, text=" Options Avancées & Sécurité ")
        frame_options.pack(fill="x", **padding)

        self.var_use_tor = tk.BooleanVar(value=False)
        self.chk_tor = ttk.Checkbutton(
            frame_options, text="Activer le proxy SOCKS5 Tor (127.0.0.1:9050)", variable=self.var_use_tor
        )
        self.chk_tor.pack(anchor="w", **padding)

        self.var_dry_run = tk.BooleanVar(value=False)
        self.chk_dry_run = ttk.Checkbutton(
            frame_options, text="Mode Simulation / Dry-Run (Compter sans télécharger)", variable=self.var_dry_run
        )
        self.chk_dry_run.pack(anchor="w", **padding)

        frame_filter = ttk.LabelFrame(self, text=" Filtrage par extension (Optionnel) ")
        frame_filter.pack(fill="x", **padding)

        ttk.Label(frame_filter, text="Extensions autorisées (ex: pdf,zip,docx - vide = tout) :").pack(
            anchor="w", **padding
        )
        self.entry_extensions = ttk.Entry(frame_filter)
        self.entry_extensions.pack(fill="x", expand=True, **padding)

        frame_proto = ttk.LabelFrame(self, text=" Configuration du protocole ")
        frame_proto.pack(fill="x", **padding)
        frame_proto.columnconfigure(1, weight=1)
        frame_proto.columnconfigure(2, weight=1)

        ttk.Label(frame_proto, text="Protocole :").grid(row=0, column=0, sticky="w", **padding)
        self.var_protocol = tk.StringVar(value="IMAP")
        self.rb_imap = ttk.Radiobutton(
            frame_proto, text="IMAP", variable=self.var_protocol, value="IMAP", command=self.update_protocol_choices
        )
        self.rb_imap.grid(row=0, column=1, sticky="w", **padding)
        self.rb_pop3 = ttk.Radiobutton(
            frame_proto, text="POP3", variable=self.var_protocol, value="POP3", command=self.update_protocol_choices
        )
        self.rb_pop3.grid(row=0, column=2, sticky="w", **padding)

        self.var_force_server = tk.BooleanVar(value=False)
        self.chk_force_server = ttk.Checkbutton(
            frame_proto,
            text="Forcer un serveur unique (désactive la détection auto)",
            variable=self.var_force_server,
            command=self.toggle_server_mode,
        )
        self.chk_force_server.grid(row=1, column=0, columnspan=3, sticky="w", **padding)

        ttk.Label(frame_proto, text="Serveur :").grid(row=2, column=0, sticky="w", **padding)
        self.combo_server = ttk.Combobox(
            frame_proto, values=list(SERVEURS_IMAP_CONNUS.keys()), state="disabled"
        )
        self.combo_server.current(0)
        self.combo_server.grid(row=2, column=1, columnspan=2, sticky="ew", **padding)

        frame_perf = ttk.LabelFrame(self, text=" Performance ")
        frame_perf.pack(fill="x", **padding)
        frame_perf.columnconfigure(1, weight=1)

        ttk.Label(frame_perf, text="Nombre de threads simultanés :").grid(row=0, column=0, sticky="w", **padding)
        self.slider_threads = ttk.Scale(
            frame_perf, from_=1, to=10, orient="horizontal", command=self.update_thread_label
        )
        self.slider_threads.set(3)
        self.slider_threads.grid(row=0, column=1, sticky="ew", **padding)

        self.lbl_threads_val = ttk.Label(frame_perf, text="3", width=3, anchor="e")
        self.lbl_threads_val.grid(row=0, column=2, sticky="e", **padding)

        frame_dest = ttk.LabelFrame(self, text=" Dossier de destination ")
        frame_dest.pack(fill="x", **padding)

        self.entry_folder = ttk.Entry(frame_dest)
        self.entry_folder.insert(0, os.path.join(os.path.expanduser("~"), "Downloads", "Pieces_Jointes_Mails"))
        self.entry_folder.pack(side="left", fill="x", expand=True, **padding)

        btn_browse_folder = ttk.Button(frame_dest, text="Parcourir...", command=self.select_folder)
        btn_browse_folder.pack(side="right", **padding)

        frame_progress = ttk.LabelFrame(self, text=" Progression globale ")
        frame_progress.pack(fill="x", **padding)

        self.progress_bar = ttk.Progressbar(frame_progress, orient="horizontal", mode="determinate")
        self.progress_bar.pack(fill="x", expand=True, **padding)

        self.btn_start = ttk.Button(self, text="Démarrer le traitement", command=self.start_download)
        self.btn_start.pack(fill="x", **padding)

        frame_log = ttk.LabelFrame(self, text=" Journal des actions ")
        frame_log.pack(fill="both", expand=True, **padding)

        log_container = ttk.Frame(frame_log)
        log_container.pack(fill="both", expand=True, **padding)

        scrollbar_log = ttk.Scrollbar(log_container, orient="vertical")
        scrollbar_log.pack(side="right", fill="y")

        self.txt_log = tk.Text(
            log_container,
            height=8,
            state="disabled",
            wrap="word",
            yscrollcommand=scrollbar_log.set,
        )
        self.txt_log.pack(side="left", fill="both", expand=True)
        scrollbar_log.config(command=self.txt_log.yview)

    def update_protocol_choices(self):
        if self.var_protocol.get() == "IMAP":
            self.combo_server["values"] = list(SERVEURS_IMAP_CONNUS.keys())
        else:
            self.combo_server["values"] = list(SERVEURS_POP3_CONNUS.keys())
        self.combo_server.current(0)

    def toggle_server_mode(self):
        if self.var_force_server.get():
            self.combo_server.config(state="readonly")
        else:
            self.combo_server.config(state="disabled")

    def update_thread_label(self, val):
        self.lbl_threads_val.config(text=str(int(float(val))))

    def log(self, text):
        self.txt_log.config(state="normal")
        self.txt_log.insert("end", text + "\n")
        self.txt_log.see("end")
        self.txt_log.config(state="disabled")

    def select_account_file(self):
        filename = filedialog.askopenfilename(
            title="Sélectionner le fichier de comptes",
            filetypes=[("Fichiers texte", "*.txt"), ("Tous les fichiers", "*.*")],
        )
        if filename:
            try:
                with open(filename, "r", encoding="utf-8", errors="ignore") as f:
                    lines = f.readlines()

                self.accounts_list = []
                for line in lines:
                    line = line.strip()
                    if not line or line.startswith("#"):
                        continue
                    parts = re.split(r"[:;,\|\t]", line)
                    if len(parts) >= 2:
                        email_addr = parts[0].strip()
                        password = parts[1].strip()
                        if email_addr and password:
                            self.accounts_list.append((email_addr, password))

                self.lbl_file_path.config(
                    text=os.path.basename(filename) + f" ({len(self.accounts_list)} comptes)",
                    foreground="black",
                )
                self.log(f"Fichier chargé avec succès : {len(self.accounts_list)} compte(s) valide(s) trouvé(s).")
            except Exception as e:
                messagebox.showerror("Erreur", f"Impossible de lire le fichier :\n{e}")

    def select_folder(self):
        folder = filedialog.askdirectory()
        if folder:
            self.entry_folder.delete(0, "end")
            self.entry_folder.insert(0, folder)

    def get_server_address(self, email_addr):
        proto = self.var_protocol.get()
        if self.var_force_server.get():
            selected_key = self.combo_server.get()
            if proto == "IMAP":
                return SERVEURS_IMAP_CONNUS.get(selected_key)
            else:
                return SERVEURS_POP3_CONNUS.get(selected_key)
        else:
            try:
                domain = email_addr.split("@")[1].lower()
                if proto == "IMAP":
                    return DOMAINES_IMAP_DEFAUT.get(domain, f"imap.{domain}")
                else:
                    return DOMAINES_POP3_DEFAUT.get(domain, f"pop.{domain}")
            except Exception:
                return None

    def start_download(self):
        if not self.accounts_list:
            messagebox.showwarning("Attention", "Veuillez d'abord sélectionner un fichier .txt valide.")
            return

        output_dir = self.entry_folder.get().strip()
        if not output_dir:
            messagebox.showwarning("Attention", "Veuillez spécifier un dossier de destination.")
            return

        max_threads = int(self.slider_threads.get())
        proto = self.var_protocol.get()
        use_tor = self.var_use_tor.get()
        is_dry_run = self.var_dry_run.get()

        if use_tor and socks is None:
            messagebox.showerror(
                "Erreur",
                "Le module 'PySocks' n'est pas installé.\nVeuillez exécuter: 'pip install PySocks'.",
            )
            return

        raw_exts = self.entry_extensions.get().strip()
        allowed_exts = []
        if raw_exts:
            allowed_exts = [e.strip().lower().lstrip(".") for e in raw_exts.split(",")]

        self.btn_start.config(state="disabled")
        self.progress_bar["value"] = 0
        self.progress_bar["maximum"] = len(self.accounts_list)

        mode_txt = "SIMULATION (Dry-Run)" if is_dry_run else "TÉLÉCHARGEMENT"
        self.log(
            f"--- Début du traitement [{mode_txt}] (Protocole : {proto} | Tor : {'Activé' if use_tor else 'Désactivé'}) ---"
        )

        threading.Thread(
            target=self.run_all_accounts,
            args=(output_dir, max_threads, proto, use_tor, is_dry_run, allowed_exts),
            daemon=True,
        ).start()

    def process_single_account(
        self, email_addr, password, output_dir, stats, proto, use_tor, is_dry_run, allowed_exts
    ):
        if use_tor and socks:
            socks.set_default_proxy(socks.SOCKS5, "127.0.0.1", 9050)
            socket.socket = socks.socksocket

        server = self.get_server_address(email_addr)
        if not server:
            self.log(f"[{email_addr}] Impossible de déterminer le serveur {proto}.")
            stats["logs"].append(f"[{email_addr}] Erreur : Serveur introuvable")
            return

        safe_folder_name = "".join(c for c in email_addr if c.isalnum() or c in "._-@")
        account_dir = os.path.join(output_dir, safe_folder_name)
        if not is_dry_run:
            os.makedirs(account_dir, exist_ok=True)

        downloaded_count = 0

        try:
            if proto == "IMAP":
                self.log(f"[{email_addr}] Connexion IMAP à {server}...")
                mail = imaplib.IMAP4_SSL(server)
                mail.login(email_addr, password)
                mail.select("INBOX")

                status, messages = mail.search(None, "ALL")
                if status != "OK":
                    self.log(f"[{email_addr}] Erreur d'accès à la boîte IMAP.")
                    mail.logout()
                    stats["logs"].append(f"[{email_addr}] Erreur d'accès boîte IMAP (Statut: {status})")
                    return

                email_ids = messages[0].split()
                self.log(f"[{email_addr}] {len(email_ids)} message(s) trouvé(s).")

                for e_id in email_ids:
                    status, data = mail.fetch(e_id, "(RFC822)")
                    if status != "OK":
                        continue
                    msg = email.message_from_bytes(data[0][1])

                    for part in msg.walk():
                        if part.get_content_maintype() == "multipart" or part.get("Content-Disposition") is None:
                            continue
                        filename = part.get_filename()
                        if filename:
                            ext = filename.split(".")[-1].lower() if "." in filename else ""
                            if allowed_exts and ext not in allowed_exts:
                                continue

                            safe_filename = "".join(c for c in filename if c.isalnum() or c in "._- ")
                            filepath = os.path.join(account_dir, safe_filename)

                            if not is_dry_run and os.path.exists(filepath):
                                base, extension = os.path.splitext(safe_filename)
                                counter = 1
                                while os.path.exists(filepath):
                                    safe_filename = f"{base}_{counter}{extension}"
                                    filepath = os.path.join(account_dir, safe_filename)
                                    counter += 1

                            payload = part.get_payload(decode=True)
                            if payload:
                                if not is_dry_run:
                                    with open(filepath, "wb") as f:
                                        f.write(payload)
                                downloaded_count += 1
                                stats["total_files"] += 1

                mail.logout()

            else:
                self.log(f"[{email_addr}] Connexion POP3 SSL à {server}...")
                mail = poplib.POP3_SSL(server)
                mail.user(email_addr)
                mail.pass_(password)

                num_messages = len(mail.list()[1])
                self.log(f"[{email_addr}] {num_messages} message(s) trouvé(s).")

                for i in range(num_messages):
                    resp, lines, octets = mail.retr(i + 1)
                    raw_email = b"\r\n".join(lines)
                    msg = email.message_from_bytes(raw_email)

                    for part in msg.walk():
                        if part.get_content_maintype() == "multipart" or part.get("Content-Disposition") is None:
                            continue
                        filename = part.get_filename()
                        if filename:
                            ext = filename.split(".")[-1].lower() if "." in filename else ""
                            if allowed_exts and ext not in allowed_exts:
                                continue

                            safe_filename = "".join(c for c in filename if c.isalnum() or c in "._- ")
                            filepath = os.path.join(account_dir, safe_filename)

                            if not is_dry_run and os.path.exists(filepath):
                                base, extension = os.path.splitext(safe_filename)
                                counter = 1
                                while os.path.exists(filepath):
                                    safe_filename = f"{base}_{counter}{extension}"
                                    filepath = os.path.join(account_dir, safe_filename)
                                    counter += 1

                            payload = part.get_payload(decode=True)
                            if payload:
                                if not is_dry_run:
                                    with open(filepath, "wb") as f:
                                        f.write(payload)
                                downloaded_count += 1
                                stats["total_files"] += 1

                mail.quit()

            msg_res = f"[{email_addr}] Succès ({downloaded_count} pièce(s) {'trouvée(s)' if is_dry_run else 'enregistrée(s)'})."
            self.log(msg_res)
            stats["logs"].append(msg_res)

        except Exception as e:
            err_msg = f"[{email_addr}] Erreur de connexion / authentification : {e}"
            self.log(err_msg)
            stats["logs"].append(err_msg)

    def run_all_accounts(self, output_dir, max_threads, proto, use_tor, is_dry_run, allowed_exts):
        try:
            if not is_dry_run:
                os.makedirs(output_dir, exist_ok=True)

            stats = {"total_files": 0, "logs": []}
            active_threads = []
            completed_accounts = 0

            for email_addr, password in self.accounts_list:
                t = threading.Thread(
                    target=self.process_single_account,
                    args=(email_addr, password, output_dir, stats, proto, use_tor, is_dry_run, allowed_exts),
                )
                active_threads.append(t)
                t.start()

                while len(active_threads) >= max_threads:
                    for th in active_threads:
                        if not th.is_alive():
                            active_threads.remove(th)
                            completed_accounts += 1
                            self.progress_bar["value"] = completed_accounts
                    threading.Event().wait(0.2)

            for t in active_threads:
                t.join()
                completed_accounts += 1
                self.progress_bar["value"] = completed_accounts

            if not is_dry_run:
                report_path = os.path.join(output_dir, "rapport_execution.txt")
                try:
                    with open(report_path, "w", encoding="utf-8") as rep:
                        rep.write("=== RAPPORT D'EXECUTION - TELECHARGEMENT DE MAILS ===\n")
                        rep.write(f"Total fichiers récupérés : {stats['total_files']}\n\n")
                        rep.write("\n".join(stats["logs"]))
                    self.log(f"Rapport de log généré : {report_path}")
                except Exception as ex:
                    self.log(f"Impossible d'écrire le rapport de log : {ex}")

            self.log(f"--- Traitement terminé ! Total : {stats['total_files']} fichier(s) traité(s) ---")
            messagebox.showinfo(
                "Succès",
                f"Traitement terminé.\nTotal : {stats['total_files']} fichier(s) pris en compte.",
            )

        except Exception as e:
            self.log(f"Erreur globale : {e}")
            messagebox.showerror("Erreur", f"Une erreur s'est produite :\n{e}")

        finally:
            self.btn_start.config(state="normal")


if __name__ == "__main__":
    app = ApplicationMail()
    app.mainloop()
