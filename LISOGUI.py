import os
import subprocess
import threading
import shutil
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog
import ttkbootstrap as tb

# --- Root manager ---
class RootManager:
    def __init__(self, master):
        self.master = master
        self.password = None
        self.ask_password()

    def ask_password(self):
        self.password = simpledialog.askstring("Root пароль",
                                               "Введите пароль для sudo:",
                                               parent=self.master,
                                               show="*")
        if not self.password:
            messagebox.showerror("Ошибка", "Пароль не введен")
            self.master.destroy()

    def run(self, cmd):
        full_cmd = ['sudo', '-S'] + cmd
        try:
            subprocess.run(full_cmd, input=f"{self.password}\n".encode(), check=True)
            return True
        except subprocess.CalledProcessError:
            messagebox.showerror("Ошибка", f"Ошибка выполнения команды: {' '.join(cmd)}")
            return False

# --- Disk manager ---
class DiskManager:
    def list_disks(self):
        disks = []
        try:
            output = subprocess.check_output(['lsblk', '-dno', 'NAME,SIZE,MODEL']).decode().strip().split('\n')
            for line in output:
                parts = line.split()
                if len(parts) >= 3:
                    disks.append({'name': parts[0], 'size': parts[1], 'model': ' '.join(parts[2:])})
        except Exception as e:
            print(f"Error listing disks: {e}")
        return disks

# --- Disk card ---
class DiskCard(tb.Frame):
    def __init__(self, master, disk, select_var, *args, **kwargs):
        super().__init__(master, *args, **kwargs, bootstyle="secondary")
        self.disk = disk
        self.select_var = select_var
        self.radio = tb.Radiobutton(self, text=f"{disk['name']} - {disk['size']} - {disk['model']}",
                                    variable=select_var, value=disk['name'], bootstyle="info")
        self.radio.pack(fill='x', padx=10, pady=10)

# --- Main GUI ---
class LISOApp(tb.Window):
    def __init__(self):
        super().__init__(themename="darkly")
        self.title("LISO Modern GUI")
        self.geometry("800x600")

        tb.Label(self, text="LISO - Modern USB/ISO Tool", font=("Arial", 20, "bold"), bootstyle="info").pack(pady=15)
        tb.Label(self, text="Выберите диск для работы:", font=("Arial", 12)).pack()

        # Root manager
        self.root_manager = RootManager(self)

        # Disk manager
        self.disk_manager = DiskManager()
        self.selected_disk = tk.StringVar()
        self.cards_frame = tb.Frame(self)
        self.cards_frame.pack(pady=10, fill='x')

        tb.Button(self, text="Обновить список дисков", command=self.refresh_disks, bootstyle="success", width=25).pack(pady=5)

        # Actions
        actions_frame = tb.Frame(self)
        actions_frame.pack(pady=20)

        self.copy_btn = tb.Button(actions_frame, text="Скопировать файлы", command=self.copy_files_thread, bootstyle="primary", width=25)
        self.copy_btn.grid(row=0, column=0, padx=20, pady=10)

        self.write_btn = tb.Button(actions_frame, text="Записать ISO", command=self.write_iso_thread, bootstyle="danger", width=25)
        self.write_btn.grid(row=0, column=1, padx=20, pady=10)

        self.exit_btn = tb.Button(actions_frame, text="Выход", command=self.quit, bootstyle="secondary", width=25)
        self.exit_btn.grid(row=1, column=0, columnspan=2, pady=20)

        # Progressbar (скрыта по умолчанию)
        self.progress_frame = tb.Frame(self)
        self.progress_frame.pack(fill='x', padx=30, pady=10)
        self.progress = tb.IntVar()
        self.progressbar = tb.Progressbar(self.progress_frame, variable=self.progress, bootstyle="success-striped", maximum=100)
        self.progressbar.pack(fill='x')
        self.progress_frame.pack_forget()  # скрываем по умолчанию

        self.refresh_disks()

    def refresh_disks(self):
        for widget in self.cards_frame.winfo_children():
            widget.destroy()

        disks = self.disk_manager.list_disks()
        for disk in disks:
            card = DiskCard(self.cards_frame, disk, self.selected_disk)
            card.pack(fill='x', padx=20, pady=5)

        if disks:
            self.selected_disk.set(disks[0]['name'])

    def get_selected_disk(self):
        return self.selected_disk.get()

    # Threaded copy files
    def copy_files_thread(self):
        threading.Thread(target=self.copy_files_gui, daemon=True).start()

    def copy_files_gui(self):
        disk = self.get_selected_disk()
        if not disk:
            messagebox.showerror("Ошибка", "Выберите диск.")
            return
        dest = filedialog.askdirectory(title="Выберите директорию для копирования")
        if not dest:
            return

        self.progress_frame.pack(fill='x', padx=30, pady=10)
        self.progress.set(0)

        src_path = f'/dev/{disk}'
        total_files = sum([len(files) for r, d, files in os.walk(src_path)])
        copied_files = 0

        for root_dir, dirs, files in os.walk(src_path):
            rel_path = os.path.relpath(root_dir, src_path)
            dest_dir = os.path.join(dest, rel_path)
            if not os.path.exists(dest_dir):
                os.makedirs(dest_dir, exist_ok=True)
            for file in files:
                src_file = os.path.join(root_dir, file)
                dst_file = os.path.join(dest_dir, file)
                shutil.copy2(src_file, dst_file)
                copied_files += 1
                if total_files > 0:
                    percent = int(copied_files/total_files*100)
                    self.progress.set(percent)
                    self.progressbar.update_idletasks()  # обновляем GUI в реальном времени

        self.progress_frame.pack_forget()
        messagebox.showinfo("Успех", f"Файлы скопированы в {dest}")

    # Threaded ISO write
    def write_iso_thread(self):
        threading.Thread(target=self.write_iso_gui, daemon=True).start()

    def write_iso_gui(self):
        disk = self.get_selected_disk()
        if not disk:
            messagebox.showerror("Ошибка", "Выберите диск.")
            return

        iso_path = filedialog.askopenfilename(title="Выберите ISO файл", filetypes=[("ISO files", "*.iso")])
        if not iso_path:
            return

        self.progress_frame.pack(fill='x', padx=30, pady=10)
        self.progress.set(0)

        # Запуск dd с выводом в поток и обновлением прогресса
        process = subprocess.Popen(['sudo', '-S', 'dd', f'if={iso_path}', f'of=/dev/{disk}', 'bs=4M', 'status=progress', 'oflag=sync'],
                                   stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        process.stdin.write(self.root_manager.password + '\n')
        process.stdin.flush()

        for line in process.stdout:
            if line.strip():
                # примерная оценка прогресса, можно улучшить для точных данных
                self.progress.set(min(self.progress.get() + 1, 100))
                self.progressbar.update_idletasks()

        process.wait()
        self.progress.set(100)
        self.progressbar.update_idletasks()
        self.progress_frame.pack_forget()

        messagebox.showinfo("Успех", "ISO успешно записан на диск.")

if __name__ == "__main__":
    app = LISOApp()
    app.mainloop()
