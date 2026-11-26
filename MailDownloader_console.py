import imaplib
import poplib
import email
import os
import re
import argparse
import threading
import time

try:
    import socks
    import socket
except ImportError:
    socks = None

SERVEURS_IMAP = {
    "gmail.com": "imap.gmail.com",
    "hotmail.com": "imap-mail.outlook.com",
    "outlook.com": "imap-mail.outlook.com",
    "yahoo.com": "imap.mail.yahoo.com",
    "orange.fr": "imap.orange.fr",
    "sfr.fr": "imap.sfr.fr",
    "free.fr": "imap.free.fr",
}

SERVEURS_POP3 = {
    "gmail.com": "pop.gmail.com",
    "hotmail.com": "pop-mail.outlook.com",
    "outlook.com": "pop-mail.outlook.com",
    "yahoo.com": "pop.mail.yahoo.com",
    "orange.fr": "pop.orange.fr",
    "sfr.fr": "pop.sfr.fr",
    "free.fr": "pop.free.fr",
}

def setup_tor():
    if socks is None:
        print("[!] PySocks n'est pas installé. Exécutez: pip install PySocks")
        return False
    socks.set_default_proxy(socks.SOCKS5, "127.0.0.1", 9050)
    socket.socket = socks.socksocket
    print("[*] Proxy SOCKS5 Tor activé (127.0.0.1:9050)")
    return True

def parse_account_line(line):
    line = line.strip()
    if not line or line.startswith("#"):
        return None
    parts = re.split(r"[:;,\|	]", line)
    if len(parts) >= 2:
        return parts[0].strip(), parts[1].strip()
    return None

def process_account(email_addr, password, output_dir, proto="IMAP", server=None, exts=None, dry_run=False):
    if not server:
        domain = email_addr.split("@")[-1].lower() if "@" in email_addr else ""
        if proto.upper() == "IMAP":
            server = SERVEURS_IMAP.get(domain, f"imap.{domain}")
        else:
            server = SERVEURS_POP3.get(domain, f"pop.{domain}")

    safe_folder = "".join(c for c in email_addr if c.isalnum() or c in "._-@")
    account_dir = os.path.join(output_dir, safe_folder)
    if not dry_run:
        os.makedirs(account_dir, exist_ok=True)

    downloaded = 0
    print(f"[*] [{email_addr}] Connexion à {server} via {proto}...")

    try:
        if proto.upper() == "IMAP":
            mail = imaplib.IMAP4_SSL(server)
            mail.login(email_addr, password)
            mail.select("INBOX")
            status, messages = mail.search(None, "ALL")
            if status == "OK":
                email_ids = messages[0].split()
                for e_id in email_ids:
                    status, data = mail.fetch(e_id, "(RFC822)")
                    if status != "OK": continue
                    msg = email.message_from_bytes(data[0][1])
                    for part in msg.walk():
                        if part.get_content_maintype() == "multipart" or part.get("Content-Disposition") is None:
                            continue
                        filename = part.get_filename()
                        if filename:
                            ext = filename.split(".")[-1].lower() if "." in filename else ""
                            if exts and ext not in exts: continue
                            safe_filename = "".join(c for c in filename if c.isalnum() or c in "._- ")
                            filepath = os.path.join(account_dir, safe_filename)
                            if not dry_run and os.path.exists(filepath):
                                base, ext_str = os.path.splitext(safe_filename)
                                count = 1
                                while os.path.exists(filepath):
                                    safe_filename = f"{base}_{count}{ext_str}"
                                    filepath = os.path.join(account_dir, safe_filename)
                                    count += 1
                            payload = part.get_payload(decode=True)
                            if payload:
                                if not dry_run:
                                    with open(filepath, "wb") as f:
                                        f.write(payload)
                                downloaded += 1
            mail.logout()
        else:
            mail = poplib.POP3_SSL(server)
            mail.user(email_addr)
            mail.pass_(password)
            num_msgs = len(mail.list()[1])
            for i in range(num_msgs):
                resp, lines, octets = mail.retr(i + 1)
                msg = email.message_from_bytes(b"\r\n".join(lines))
                for part in msg.walk():
                    if part.get_content_maintype() == "multipart" or part.get("Content-Disposition") is None:
                        continue
                    filename = part.get_filename()
                    if filename:
                        ext = filename.split(".")[-1].lower() if "." in filename else ""
                        if exts and ext not in exts: continue
                        safe_filename = "".join(c for c in filename if c.isalnum() or c in "._- ")
                        filepath = os.path.join(account_dir, safe_filename)
                        if not dry_run and os.path.exists(filepath):
                            base, ext_str = os.path.splitext(safe_filename)
                            count = 1
                            while os.path.exists(filepath):
                                safe_filename = f"{base}_{count}{ext_str}"
                                filepath = os.path.join(account_dir, safe_filename)
                                count += 1
                        payload = part.get_payload(decode=True)
                        if payload:
                            if not dry_run:
                                with open(filepath, "wb") as f:
                                    f.write(payload)
                            downloaded += 1
            mail.quit()

        print(f"[+] [{email_addr}] Succès: {downloaded} pièce(s) jointe(s).")
    except Exception as e:
        print(f"[-] [{email_addr}] Erreur: {e}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Téléchargeur autonome de pièces jointes e-mail (Console CLI)")
    parser.add_argument("-f", "--file", required=True, help="Fichier .txt contenant les comptes (email:pass)")
    parser.add_argument("-o", "--output", default="./pieces_jointes", help="Dossier de sortie")
    parser.add_argument("-p", "--protocol", default="IMAP", choices=["IMAP", "POP3"], help="Protocole réseau")
    parser.add_argument("-s", "--server", help="Forcer un serveur unique (ex: imap.gmail.com)")
    parser.add_argument("-e", "--ext", help="Extensions autorisées séparées par des virgules (ex: pdf,docx,zip)")
    parser.add_argument("-t", "--threads", type=int, default=3, help="Nombre de threads simultanés")
    parser.add_argument("--tor", action="store_true", help="Activer le routing Tor SOCKS5")
    parser.add_argument("--dry-run", action="store_true", help="Mode simulation (compter sans télécharger)")

    args = parser.parse_args()

    if args.tor:
        setup_tor()

    exts = [e.strip().lower().lstrip(".") for e in args.ext.split(",")] if args.ext else None

    accounts = []
    with open(args.file, "r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            acc = parse_account_line(line)
            if acc:
                accounts.append(acc)

    print(f"[*] {len(accounts)} compte(s) chargé(s). Démarrage du traitement...")

    active_threads = []
    for email_addr, password in accounts:
        t = threading.Thread(
            target=process_account,
            args=(email_addr, password, args.output, args.protocol, args.server, exts, args.dry_run)
        )
        active_threads.append(t)
        t.start()

        while len(active_threads) >= args.threads:
            for th in active_threads:
                if not th.is_alive():
                    active_threads.remove(th)
            time.sleep(0.2)

    for t in active_threads:
        t.join()

    print("[*] Traitement terminé avec succès !")
