"""CustomTkinter interface for AutoShutDown."""

from __future__ import annotations

import math
import sys
from datetime import datetime
from pathlib import Path
from tkinter import messagebox
from typing import cast

import customtkinter as ctk

from autoshutdown.power import PowerAction, WindowsPowerOperations
from autoshutdown.scheduling import TimerController, next_occurrence, parse_countdown


_ACTION_LABELS = {
    PowerAction.SHUTDOWN: "Shutdown",
    PowerAction.RESTART: "Restart",
    PowerAction.SLEEP: "Sleep",
    PowerAction.HIBERNATE: "Hibernate",
    PowerAction.LOCK: "Lock",
}


def _resource_path(relative_path: str) -> Path:
    bundle_root = getattr(sys, "_MEIPASS", None)
    root = Path(bundle_root) if bundle_root else Path(__file__).resolve().parent.parent
    return root / relative_path


class AutoShutDownApp(ctk.CTk):
    def __init__(self) -> None:
        super().__init__()
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        self.title("AutoShutDown")
        self.geometry("620x730")
        self.minsize(540, 680)
        self.configure(fg_color="#10131A")
        icon_path = _resource_path("assets/AutoShutDown.ico")
        if icon_path.is_file():
            self.iconbitmap(str(icon_path))

        self._power = WindowsPowerOperations()
        self._timer = TimerController(
            scheduler=self,
            power=self._power,
            on_tick=self._update_countdown,
            on_warning=self._show_warning,
            on_complete=self._show_complete,
            on_cancel=self._show_cancelled,
            on_error=self._show_error,
        )
        self._closing = False
        self._build_ui()
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    def _build_ui(self) -> None:
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        content = ctk.CTkFrame(self, fg_color="transparent")
        content.grid(row=0, column=0, sticky="nsew", padx=28, pady=(22, 16))
        content.grid_columnconfigure(0, weight=1)

        header = ctk.CTkFrame(content, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", pady=(0, 18))
        ctk.CTkLabel(
            header,
            text="◷",
            font=ctk.CTkFont(size=29, weight="bold"),
            text_color="#62A5FF",
        ).pack(side="left", padx=(0, 11))
        title_block = ctk.CTkFrame(header, fg_color="transparent")
        title_block.pack(side="left", anchor="w")
        ctk.CTkLabel(
            title_block,
            text="AutoShutDown",
            font=ctk.CTkFont(size=23, weight="bold"),
            text_color="#F3F5F8",
        ).pack(anchor="w")
        ctk.CTkLabel(
            title_block,
            text="Schedule a Windows power action",
            font=ctk.CTkFont(size=12),
            text_color="#9099A8",
        ).pack(anchor="w", pady=(1, 0))

        card = ctk.CTkFrame(content, fg_color="#191E28", corner_radius=18)
        card.grid(row=1, column=0, sticky="nsew")
        card.grid_columnconfigure(0, weight=1)

        action_row = ctk.CTkFrame(card, fg_color="transparent")
        action_row.grid(row=0, column=0, sticky="ew", padx=22, pady=(20, 14))
        action_row.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(
            action_row,
            text="Power action",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color="#DDE2EA",
        ).grid(row=0, column=0, sticky="w", padx=(0, 18))
        self._action_menu = ctk.CTkOptionMenu(
            action_row,
            values=[action.value for action in PowerAction],
            width=190,
            height=36,
            corner_radius=10,
            fg_color="#283140",
            button_color="#35465D",
            button_hover_color="#415775",
            text_color="#F3F5F8",
            command=self._on_action_change,
        )
        self._action_menu.set(PowerAction.SHUTDOWN.value)
        self._action_menu.grid(row=0, column=1, sticky="e")

        self._mode_selector = ctk.CTkSegmentedButton(
            card,
            values=["Countdown", "Specific Time"],
            command=self._on_mode_change,
            selected_color="#3478D4",
            selected_hover_color="#2867BE",
            unselected_color="#242B37",
            unselected_hover_color="#303A49",
            text_color="#EAF0F8",
            corner_radius=10,
            height=37,
        )
        self._mode_selector.set("Countdown")
        self._mode_selector.grid(row=1, column=0, sticky="ew", padx=22, pady=(0, 16))

        self._countdown_inputs = ctk.CTkFrame(card, fg_color="transparent")
        self._countdown_inputs.grid(row=2, column=0, sticky="ew", padx=22)
        self._countdown_inputs.grid_columnconfigure((0, 1, 2), weight=1)
        self._duration_entries: list[ctk.CTkEntry] = []
        for column, label in enumerate(("Hours", "Minutes", "Seconds")):
            group = ctk.CTkFrame(self._countdown_inputs, fg_color="transparent")
            group.grid(row=0, column=column, sticky="ew", padx=(0 if column == 0 else 6, 0))
            ctk.CTkLabel(
                group,
                text=label,
                font=ctk.CTkFont(size=11),
                text_color="#9BA5B4",
            ).pack(anchor="w", pady=(0, 6))
            entry = ctk.CTkEntry(
                group,
                height=43,
                justify="center",
                font=ctk.CTkFont(size=18, weight="bold"),
                corner_radius=10,
                fg_color="#11151D",
                border_color="#2A3341",
                text_color="#F3F5F8",
            )
            entry.insert(0, "00")
            entry.pack(fill="x")
            self._duration_entries.append(entry)

        self._specific_inputs = ctk.CTkFrame(card, fg_color="transparent")
        self._specific_inputs.grid(row=2, column=0, sticky="ew", padx=22)
        self._specific_inputs.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(
            self._specific_inputs,
            text="24-hour time",
            font=ctk.CTkFont(size=11),
            text_color="#9BA5B4",
        ).pack(anchor="w", pady=(0, 6))
        time_fields = ctk.CTkFrame(self._specific_inputs, fg_color="transparent")
        time_fields.pack(anchor="w")
        self._hour_entry = ctk.CTkEntry(
            time_fields, width=88, height=43, justify="center",
            font=ctk.CTkFont(size=18, weight="bold"), corner_radius=10,
            fg_color="#11151D", border_color="#2A3341", text_color="#F3F5F8",
        )
        self._hour_entry.insert(0, "00")
        self._hour_entry.pack(side="left")
        ctk.CTkLabel(
            time_fields, text=":", font=ctk.CTkFont(size=20, weight="bold"),
            text_color="#AAB4C2",
        ).pack(side="left", padx=9)
        self._minute_entry = ctk.CTkEntry(
            time_fields, width=88, height=43, justify="center",
            font=ctk.CTkFont(size=18, weight="bold"), corner_radius=10,
            fg_color="#11151D", border_color="#2A3341", text_color="#F3F5F8",
        )
        self._minute_entry.insert(0, "00")
        self._minute_entry.pack(side="left")

        self._preset_frame = ctk.CTkFrame(card, fg_color="transparent")
        self._preset_frame.grid(row=3, column=0, sticky="ew", padx=22, pady=(14, 18))
        self._preset_frame.grid_columnconfigure((0, 1, 2), weight=1)
        for column, (label, duration) in enumerate(
            (("30 Minutes", 1800), ("1 Hour", 3600), ("2 Hours", 7200))
        ):
            ctk.CTkButton(
                self._preset_frame,
                text=label,
                height=34,
                corner_radius=9,
                fg_color="#242B37",
                hover_color="#303A49",
                text_color="#C9D1DD",
                font=ctk.CTkFont(size=12),
                command=lambda value=duration: self._apply_preset(value),
            ).grid(row=0, column=column, sticky="ew", padx=(0 if column == 0 else 6, 0))

        divider = ctk.CTkFrame(card, height=1, fg_color="#2A303C", corner_radius=0)
        divider.grid(row=4, column=0, sticky="ew", padx=22)

        self._timer_display = ctk.CTkLabel(
            card,
            text="00:00:00",
            font=ctk.CTkFont(family="Consolas", size=47, weight="bold"),
            text_color="#F3F5F8",
        )
        self._timer_display.grid(row=5, column=0, pady=(22, 2))
        self._action_summary = ctk.CTkLabel(
            card,
            text="Shutdown",
            font=ctk.CTkFont(size=12),
            text_color="#8F9AAA",
        )
        self._action_summary.grid(row=6, column=0, pady=(0, 15))

        self._warning_label = ctk.CTkLabel(
            card,
            text="",
            height=34,
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color="#FFC66D",
            fg_color="#302719",
            corner_radius=9,
        )
        self._warning_label.grid(row=7, column=0, sticky="ew", padx=22, pady=(0, 12))
        self._warning_label.grid_remove()

        button_row = ctk.CTkFrame(card, fg_color="transparent")
        button_row.grid(row=8, column=0, sticky="ew", padx=22, pady=(0, 18))
        button_row.grid_columnconfigure((0, 1), weight=1)
        self._start_button = ctk.CTkButton(
            button_row,
            text="Start Timer",
            height=44,
            corner_radius=11,
            fg_color="#3478D4",
            hover_color="#2867BE",
            font=ctk.CTkFont(size=14, weight="bold"),
            command=self._start_timer,
        )
        self._start_button.grid(row=0, column=0, sticky="ew", padx=(0, 6))
        self._cancel_button = ctk.CTkButton(
            button_row,
            text="Cancel Timer",
            height=44,
            corner_radius=11,
            fg_color="#353C48",
            hover_color="#464E5B",
            text_color="#DCE2EA",
            font=ctk.CTkFont(size=14, weight="bold"),
            state="disabled",
            command=self._cancel_timer,
        )
        self._cancel_button.grid(row=0, column=1, sticky="ew", padx=(6, 0))

        status_row = ctk.CTkFrame(content, fg_color="transparent")
        status_row.grid(row=2, column=0, sticky="ew", pady=(14, 0))
        self._status_dot = ctk.CTkLabel(
            status_row, text="●", font=ctk.CTkFont(size=11), text_color="#6B7788"
        )
        self._status_dot.pack(side="left", padx=(2, 8))
        self._status_label = ctk.CTkLabel(
            status_row,
            text="Ready",
            font=ctk.CTkFont(size=12),
            text_color="#A7B0BE",
        )
        self._status_label.pack(side="left")

        self._specific_inputs.grid_remove()

    def _on_action_change(self, selection: str) -> None:
        action = PowerAction(selection)
        self._action_summary.configure(text=action.value)

    def _on_mode_change(self, selection: str) -> None:
        if selection == "Countdown":
            self._specific_inputs.grid_remove()
            self._countdown_inputs.grid()
            self._preset_frame.grid()
        else:
            self._countdown_inputs.grid_remove()
            self._preset_frame.grid_remove()
            self._specific_inputs.grid()

    def _apply_preset(self, duration: int) -> None:
        self._mode_selector.set("Countdown")
        self._on_mode_change("Countdown")
        hours, remainder = divmod(duration, 3600)
        minutes, seconds = divmod(remainder, 60)
        for entry, value in zip(
            self._duration_entries, (hours, minutes, seconds), strict=True
        ):
            entry.delete(0, "end")
            entry.insert(0, f"{value:02d}")

    def _duration_from_inputs(self) -> int:
        if self._mode_selector.get() == "Countdown":
            return parse_countdown(
                *(cast(str, entry.get()) for entry in self._duration_entries)
            )

        hour_text = self._hour_entry.get().strip()
        minute_text = self._minute_entry.get().strip()
        if (
            not hour_text
            or not minute_text
            or not hour_text.isascii()
            or not minute_text.isascii()
            or not hour_text.isdigit()
            or not minute_text.isdigit()
        ):
            raise ValueError("Enter the time as two whole numbers, HH and MM.")
        now = datetime.now()
        target = next_occurrence(now, int(hour_text), int(minute_text))
        return max(1, math.ceil((target - now).total_seconds()))

    def _start_timer(self) -> None:
        try:
            duration = self._duration_from_inputs()
        except ValueError as error:
            messagebox.showerror("Invalid time", str(error), parent=self)
            return

        action = PowerAction(self._action_menu.get())
        self._set_running(True)
        self._warning_label.grid_remove()
        self._set_status("Timer running", "#62A5FF")
        try:
            self._timer.start(action, duration)
        except (RuntimeError, ValueError) as error:
            self._set_running(False)
            messagebox.showerror("Unable to start timer", str(error), parent=self)

    def _cancel_timer(self) -> None:
        if self._timer.cancel():
            return
        if self._timer.active:
            self._set_status("Could not cancel the pending Windows action", "#FF7777")

    def _update_countdown(self, seconds: int) -> None:
        hours, remainder = divmod(seconds, 3600)
        minutes, seconds = divmod(remainder, 60)
        self._timer_display.configure(text=f"{hours:02d}:{minutes:02d}:{seconds:02d}")

    def _show_warning(self, action: PowerAction, seconds: int) -> None:
        self._warning_label.configure(
            text=f"{action.value} begins in {seconds} seconds. Cancel to stop it."
        )
        self._warning_label.grid()
        self._set_status("Final warning", "#FFC66D")

    def _show_complete(self, action: PowerAction) -> None:
        self._set_running(False)
        self._timer_display.configure(text="00:00:00")
        self._warning_label.grid_remove()
        self._set_status(f"{action.value} is starting", "#6BD49A")

    def _show_cancelled(self) -> None:
        self._set_running(False)
        self._warning_label.grid_remove()
        self._timer_display.configure(text="00:00:00")
        self._set_status("Timer cancelled", "#A7B0BE")

    def _show_error(self, error: Exception) -> None:
        self._set_running(self._timer.active)
        self._set_status(f"Action failed: {error}", "#FF7777")
        messagebox.showerror("AutoShutDown error", str(error), parent=self)

    def _set_running(self, running: bool) -> None:
        self._start_button.configure(state="disabled" if running else "normal")
        self._cancel_button.configure(state="normal" if running else "disabled")
        control_state = "disabled" if running else "normal"
        self._action_menu.configure(state=control_state)
        self._mode_selector.configure(state=control_state)
        for entry in self._duration_entries:
            entry.configure(state=control_state)
        self._hour_entry.configure(state=control_state)
        self._minute_entry.configure(state=control_state)
        for button in self._preset_frame.winfo_children():
            button.configure(state=control_state)

    def _set_status(self, text: str, color: str) -> None:
        self._status_label.configure(text=text, text_color=color)
        self._status_dot.configure(text_color=color)

    def _on_close(self) -> None:
        if self._closing:
            return
        if self._timer.active:
            answer = messagebox.askyesno(
                "Timer is active",
                "Cancel the timer and close AutoShutDown?",
                parent=self,
            )
            if not answer:
                return
            if not self._timer.cancel():
                return
        self._closing = True
        self.destroy()


def run() -> None:
    app = AutoShutDownApp()
    app.mainloop()
