import os
import sys
import csv
import time
import ctypes
import socket
import platform
import subprocess
import threading
import tempfile
from datetime import datetime

import tkinter as tk
from tkinter import ttk, messagebox, filedialog

import psutil

# Optional graph library
try:
    import matplotlib
    matplotlib.use("TkAgg")
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
    GRAPH_AVAILABLE = True
except ImportError:
    GRAPH_AVAILABLE = False

# Optional PDF library
try:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.platypus import (
        SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
    )
    from reportlab.lib.styles import getSampleStyleSheet
    PDF_AVAILABLE = True
except ImportError:
    PDF_AVAILABLE = False


APP_NAME = "CheckerPC"
APP_VERSION = "2.3"
BG = "#F3F6FB"
WHITE = "#FFFFFF"
PRIMARY = "#2563EB"
TEXT = "#1E293B"
MUTED = "#64748B"
GREEN = "#16A34A"
ORANGE = "#D97706"
RED = "#DC2626"


def is_admin():
    try:
        return ctypes.windll.shell32.IsUserAnAdmin() != 0
    except Exception:
        return False


def trigger_self_uninstall():
    """
    ตรวจสอบว่าโปรแกรมถูกติดตั้งผ่านตัวติดตั้ง (มี unins000.exe) หรือรันแบบไฟล์เดี่ยว (Portable)
    รอให้โปรแกรมหลักปิดตัวสนิท 2 วินาที แล้วสั่งถอนการติดตั้งหรือลบไฟล์ตัวเองทิ้งทันที
    """
    if getattr(sys, "frozen", False):
        exe_path = os.path.abspath(sys.executable)
        app_dir = os.path.dirname(exe_path)
        uninstaller = os.path.join(app_dir, "unins000.exe")
        bat_path = os.path.join(tempfile.gettempdir(), f"cleanup_checkerpc_{os.getpid()}.bat")

        if os.path.exists(uninstaller):
            # กรณีติดตั้งผ่าน Inno Setup: รอ 2 วินาทีให้โปรแกรมปิดตัวก่อน แล้วรัน unins000.exe แบบเงียบ
            script_content = (
                "@echo off\n"
                "timeout /t 2 /nobreak >nul\n"
                f'start "" /wait "{uninstaller}" /VERYSILENT /SUPPRESSMSGBOXES /NORESTART\n'
                'del /f /q "%~f0"\n'
            )
        else:
            # กรณีรันแบบ Portable (.exe เดี่ยว): รอ 2 วินาทีแล้วลบไฟล์ .exe ทิ้ง
            script_content = (
                "@echo off\n"
                "timeout /t 2 /nobreak >nul\n"
                f'del /f /q "{exe_path}"\n'
                'del /f /q "%~f0"\n'
            )

        with open(bat_path, "w", encoding="utf-8") as f:
            f.write(script_content)

        subprocess.Popen(
            ["cmd", "/c", bat_path],
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)
        )
    else:
        messagebox.showinfo(
            "โหมดทดสอบ (Python Script)",
            "ขณะนี้รันผ่านไฟล์ .py\nระบบถอนการติดตั้งอัตโนมัติจะทำงานเมื่อแปลงเป็นไฟล์ .exe แล้วเท่านั้น"
        )


def run_command(command, timeout=20):
    """Run a Windows command and return its output."""
    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            shell=isinstance(command, str)
        )
        return (result.stdout or result.stderr).strip()
    except Exception as exc:
        return f"ไม่สามารถเรียกคำสั่งได้: {exc}"


def powershell(command, timeout=25):
    return run_command(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
         "-Command", command],
        timeout
    )


def get_system_info():
    uname = platform.uname()
    boot_time = datetime.fromtimestamp(psutil.boot_time())

    try:
        total_ram = round(psutil.virtual_memory().total / (1024 ** 3), 2)
    except Exception:
        total_ram = 0

    try:
        cpu_name = platform.processor() or "Unknown"
    except Exception:
        cpu_name = "Unknown"

    return {
        "Computer Name": socket.gethostname(),
        "User": os.environ.get("USERNAME", "Unknown"),
        "OS": f"{uname.system} {uname.release}",
        "Version": uname.version,
        "Architecture": uname.machine,
        "Processor": cpu_name,
        "CPU Cores": psutil.cpu_count(logical=False) or 0,
        "CPU Threads": psutil.cpu_count(logical=True) or 0,
        "RAM": f"{total_ram} GB",
        "Boot Time": boot_time.strftime("%Y-%m-%d %H:%M:%S"),
        "Report Time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }


def get_disk_info():
    rows = []
    for part in psutil.disk_partitions(all=False):
        try:
            usage = psutil.disk_usage(part.mountpoint)
            rows.append({
                "Drive": part.device,
                "Mount": part.mountpoint,
                "Filesystem": part.fstype,
                "Total GB": round(usage.total / (1024 ** 3), 2),
                "Used GB": round(usage.used / (1024 ** 3), 2),
                "Free GB": round(usage.free / (1024 ** 3), 2),
                "Used %": usage.percent,
            })
        except (PermissionError, OSError):
            continue
    return rows


# =========================================================
# FULL HARDWARE INVENTORY SCANNER (รายการฮาร์ดแวร์ทั้งหมดในเครื่อง)
# =========================================================

def get_full_hardware_inventory():
    inventory = []

    # 1. Computer System & Mainboard
    sys_ps = powershell(
        "$cs = Get-CimInstance Win32_ComputerSystem | Select-Object -First 1; "
        "$bb = Get-CimInstance Win32_BaseBoard | Select-Object -First 1; "
        "$bios = Get-CimInstance Win32_BIOS | Select-Object -First 1; "
        "\"$($cs.Manufacturer)|$($cs.Model)|$($cs.SystemType)|$($bb.Manufacturer) $($bb.Product)|$($bb.SerialNumber)|$($bios.SMBIOSBIOSVersion)|$($bios.SerialNumber)\""
    )
    if "|" in sys_ps:
        p = [x.strip() for x in sys_ps.split("|")]
        if len(p) >= 7:
            inventory.append(("System", "Computer Model", f"{p[0]} {p[1]} ({p[2]})", f"System S/N: {p[6]}"))
            inventory.append(("Mainboard", "Motherboard", p[3], f"Board S/N: {p[4]}"))
            inventory.append(("Mainboard", "BIOS Version", p[5], "-"))

    # 2. CPU Processors
    cpu_ps = powershell(
        "Get-CimInstance Win32_Processor | ForEach-Object { "
        "\"$($_.Name)|$($_.NumberOfCores) Cores / $($_.NumberOfLogicalProcessors) Threads @ $($_.MaxClockSpeed) MHz|$($_.SocketDesignation)\" "
        "}"
    )
    if "|" in cpu_ps:
        for idx, line in enumerate(cpu_ps.splitlines(), 1):
            p = [x.strip() for x in line.split("|")]
            if len(p) >= 3:
                inventory.append(("Processor", f"CPU #{idx}", p[0], f"{p[1]} | Socket: {p[2]}"))

    # 3. Memory (RAM) รายแผง / ราย Slot
    ram_ps = powershell(
        "Get-CimInstance Win32_PhysicalMemory | ForEach-Object { "
        "$cap = [math]::Round($_.Capacity / 1GB, 1); "
        "$mfr = if ($_.Manufacturer) { $_.Manufacturer.Trim() } else { 'Unknown' }; "
        "$part = if ($_.PartNumber) { $_.PartNumber.Trim() } else { '-' }; "
        "$loc = if ($_.DeviceLocator) { $_.DeviceLocator.Trim() } else { 'Slot' }; "
        "\"$loc|$mfr ${cap}GB @ $($_.Speed) MHz|Part: $part (S/N: $($_.SerialNumber))\" "
        "}"
    )
    if "|" in ram_ps:
        for line in ram_ps.splitlines():
            p = [x.strip() for x in line.split("|")]
            if len(p) >= 3:
                inventory.append(("Memory (RAM)", f"RAM ({p[0]})", p[1], p[2]))

    # 4. Storage Disks (Physical Drives)
    disk_ps = powershell(
        "Get-PhysicalDisk | ForEach-Object { "
        "$sz = [math]::Round($_.Size / 1GB, 1); "
        "\"$($_.FriendlyName)|${sz} GB ($($_.MediaType) / $($_.BusType))|S/N: $($_.SerialNumber)\" "
        "}"
    )
    if "|" in disk_ps:
        for idx, line in enumerate(disk_ps.splitlines(), 1):
            p = [x.strip() for x in line.split("|")]
            if len(p) >= 3:
                inventory.append(("Storage", f"Disk Drive #{idx}", f"{p[0]} — {p[1]}", p[2]))

    # 5. Graphics Cards (GPU)
    gpu_ps = powershell(
        "Get-CimInstance Win32_VideoController | ForEach-Object { "
        "$vram = if ($_.AdapterRAM -gt 0) { [math]::Round($_.AdapterRAM / 1GB, 1) } else { 0 }; "
        "\"$($_.Name)|VRAM: ${vram} GB | Res: $($_.CurrentHorizontalResolution)x$($_.CurrentVerticalResolution)|Driver: $($_.DriverVersion)\" "
        "}"
    )
    if "|" in gpu_ps:
        for idx, line in enumerate(gpu_ps.splitlines(), 1):
            p = [x.strip() for x in line.split("|")]
            if len(p) >= 3:
                inventory.append(("Graphics", f"GPU #{idx}", f"{p[0]} ({p[1]})", p[2]))

    # 6. Monitor / Display
    mon_ps = powershell(
        "Get-CimInstance Win32_DesktopMonitor -ErrorAction SilentlyContinue | ForEach-Object { "
        "\"$($_.Name)|Manufacturer: $($_.MonitorManufacturer)\" "
        "}"
    )
    if "|" in mon_ps:
        for idx, line in enumerate(mon_ps.splitlines(), 1):
            p = [x.strip() for x in line.split("|")]
            if len(p) >= 2 and p[0]:
                inventory.append(("Display", f"Monitor #{idx}", p[0], p[1]))

    # 7. Network Adapters (LAN / Wi-Fi / Bluetooth)
    nic_ps = powershell(
        "Get-CimInstance Win32_NetworkAdapter | Where-Object { $_.PhysicalAdapter -eq $true } | ForEach-Object { "
        "\"$($_.Name)|MAC: $($_.MACAddress)|Manufacturer: $($_.Manufacturer)\" "
        "}"
    )
    if "|" in nic_ps:
        for idx, line in enumerate(nic_ps.splitlines(), 1):
            p = [x.strip() for x in line.split("|")]
            if len(p) >= 3:
                inventory.append(("Network", f"Network Adapter #{idx}", p[0], f"{p[1]} | {p[2]}"))

    # 8. Audio / Sound Devices
    snd_ps = powershell(
        "Get-CimInstance Win32_SoundDevice | ForEach-Object { "
        "\"$($_.Name)|$($_.Manufacturer)\" "
        "}"
    )
    if "|" in snd_ps:
        for idx, line in enumerate(snd_ps.splitlines(), 1):
            p = [x.strip() for x in line.split("|")]
            if len(p) >= 2 and p[0]:
                inventory.append(("Audio", f"Sound Device #{idx}", p[0], f"By: {p[1]}"))

    # 9. Camera / Bluetooth / USB Devices
    pnp_ps = powershell(
        "Get-PnpDevice -PresentOnly | Where-Object { $_.Class -in @('Camera', 'Bluetooth', 'Biometric', 'USB') -and $_.FriendlyName -notlike '*Root Hub*' -and $_.FriendlyName -notlike '*Host Controller*' } | "
        "Select-Object -First 25 | ForEach-Object { \"$($_.Class)|$($_.FriendlyName)|$($_.Manufacturer)\" }"
    )
    if "|" in pnp_ps:
        seen = set()
        for line in pnp_ps.splitlines():
            p = [x.strip() for x in line.split("|")]
            if len(p) >= 3 and p[1] and p[1] not in seen:
                seen.add(p[1])
                inventory.append((f"Peripheral ({p[0]})", p[0], p[1], f"By: {p[2]}"))

    return inventory


# =========================================================
# DEEP HARDWARE HEALTH & SPEC SCANNER
# =========================================================

def run_hardware_health_scan():
    rows = []

    # 1. CPU Spec & Thermal / Load
    cpu_name = powershell(
        "(Get-CimInstance Win32_Processor | Select-Object -First 1 -ExpandProperty Name)"
    ) or platform.processor() or "Unknown CPU"
    cpu_status_wmi = powershell(
        "(Get-CimInstance Win32_Processor | Select-Object -First 1 -ExpandProperty Status)"
    )
    cores = psutil.cpu_count(logical=False) or 0
    threads = psutil.cpu_count(logical=True) or 0
    freq = psutil.cpu_freq()
    freq_str = f" @ {freq.current:.0f} MHz" if freq else ""
    cpu_load = psutil.cpu_percent(interval=0.8)

    temp_out = powershell(
        "$t = Get-CimInstance -Namespace root\\wmi -ClassName MSAcpi_ThermalZoneTemperature -ErrorAction SilentlyContinue | Select-Object -First 1; "
        "if ($t -and $t.CurrentTemperature) { [math]::Round(($t.CurrentTemperature - 2732) / 10.0, 1) }"
    )
    temp_str = ""
    temp_val = None
    try:
        temp_val = float(temp_out.strip())
        if 10 < temp_val < 120:
            temp_str = f" | อุณหภูมิ: {temp_val}°C"
    except ValueError:
        pass

    cpu_detail = f"{cpu_name.strip()} ({cores}C/{threads}T{freq_str}) | Load: {cpu_load}%{temp_str}"
    if (cpu_status_wmi and cpu_status_wmi.strip() != "OK") or (temp_val and temp_val >= 90):
        rows.append(("CPU Processor", cpu_detail, "FAIL", 2.0, "CPU ร้อนจัดหรือสถานะผิดปกติ ตรวจสอบพัดลม/ซิลิโคนระบายความร้อน"))
    elif (temp_val and temp_val >= 80) or cpu_load >= 85:
        rows.append(("CPU Processor", cpu_detail, "WARNING", 2.0, "อุณหภูมิหรือโหลด CPU ค่อนข้างสูง ควรตรวจสอบการระบายอากาศ"))
    else:
        rows.append(("CPU Processor", cpu_detail, "PASS", 2.0, "การทำงานและอุณหภูมิ CPU ปกติ"))

    # 2. Memory (RAM) Hardware & Slots
    mem = psutil.virtual_memory()
    total_gb = round(mem.total / (1024 ** 3), 2)
    ram_slots_info = powershell(
        "$arr = Get-CimInstance Win32_PhysicalMemoryArray | Select-Object -First 1; "
        "$sticks = @(Get-CimInstance Win32_PhysicalMemory); "
        "$spd = ($sticks | Select-Object -First 1 -ExpandProperty Speed); "
        "\"$($sticks.Count)|$($arr.MemoryDevices)|$spd\""
    )
    slot_detail = ""
    if "|" in ram_slots_info:
        s_parts = ram_slots_info.split("|")
        used_s, max_s, spd = s_parts[0].strip(), s_parts[1].strip(), s_parts[2].strip()
        spd_txt = f" ({spd} MHz)" if spd.isdigit() else ""
        slot_detail = f" | ติดตั้ง {used_s}/{max_s} Slots{spd_txt}"

    ram_detail = f"ความจุ {total_gb} GB (ใช้งานอยู่ {mem.percent}%){slot_detail}"
    if total_gb < 4:
        rows.append(("Memory (RAM)", ram_detail, "FAIL", 1.5, "ความจุ RAM น้อยเกินไปสำหรับ Windows ยุคใหม่ แนะนำอัปเกรดเป็น 8-16 GB"))
    elif total_gb < 8 or mem.percent >= 88:
        rows.append(("Memory (RAM)", ram_detail, "WARNING", 1.5, "RAM ใช้งานใกล้เต็มหรือความจุ 4GB ควรเพิ่ม RAM หากเปิดหลายโปรแกรม"))
    else:
        rows.append(("Memory (RAM)", ram_detail, "PASS", 1.5, "ฮาร์ดแวร์หน่วยความจำพร้อมใช้งานดี"))

    # 3. Storage Physical Disks (S.M.A.R.T., Wear Level, Temp)
    disk_ps = powershell(
        "Get-PhysicalDisk | ForEach-Object { "
        "$rel = $_ | Get-StorageReliabilityCounter -ErrorAction SilentlyContinue; "
        "$wear = if ($rel -and $null -ne $rel.Wear) { $rel.Wear } else { 'N/A' }; "
        "$tmp = if ($rel -and $null -ne $rel.Temperature) { $rel.Temperature } else { 'N/A' }; "
        "$err = if ($rel -and $null -ne $rel.ReadErrorsTotal) { $rel.ReadErrorsTotal } else { 0 }; "
        "$sz = [math]::Round($_.Size / 1GB, 0); "
        "\"$($_.FriendlyName)|$($_.MediaType)|$($_.BusType)|${sz}GB|$($_.HealthStatus)|$($_.OperationalStatus)|$wear|$tmp|$err\" "
        "}"
    )

    if disk_ps and "|" in disk_ps:
        for idx, line in enumerate(disk_ps.splitlines(), start=1):
            parts = line.split("|")
            if len(parts) < 9:
                continue
            d_name, m_type, bus, sz, h_stat, op_stat, wear, d_temp, r_err = [p.strip() for p in parts[:9]]
            extra = []
            if wear != "N/A" and wear.isdigit():
                life_left = max(0, 100 - int(wear))
                extra.append(f"อายุคงเหลือ ~{life_left}% (Wear {wear}%)")
            if d_temp != "N/A" and d_temp.isdigit():
                extra.append(f"Temp {d_temp}°C")
            extra_str = f" | {', '.join(extra)}" if extra else ""

            d_detail = f"{d_name} ({m_type}/{bus}, {sz}) — สถานะ: {h_stat} ({op_stat}){extra_str}"

            wear_bad = wear.isdigit() and int(wear) >= 85
            wear_warn = wear.isdigit() and int(wear) >= 65
            temp_bad = d_temp.isdigit() and int(d_temp) >= 65

            if h_stat != "Healthy" or op_stat != "OK" or wear_bad or temp_bad:
                rows.append((f"Storage Disk #{idx}", d_detail, "FAIL", 2.5, "ฮาร์ดดิสก์/SSD มีความเสี่ยงเสียหายหรือเสื่อมสภาพสูง ให้สำรองข้อมูลทันที!"))
            elif wear_warn:
                rows.append((f"Storage Disk #{idx}", d_detail, "WARNING", 2.5, "SSD เริ่มมีการสึกหรอสะสม ควรหมั่นสำรองข้อมูลสำคัญ"))
            else:
                rows.append((f"Storage Disk #{idx}", d_detail, "PASS", 2.5, "สุขภาพ S.M.A.R.T. ของดิสก์สมบูรณ์ปกติ"))
    else:
        rows.append(("Storage Disk", "ไม่สามารถอ่านค่า PhysicalDisk S.M.A.R.T. ได้", "WARNING", 2.0, "ลองรันโปรแกรมแบบ Administrator เพื่ออ่านค่า S.M.A.R.T."))

    # 4. GPU (Graphics Card) Health & Driver
    gpu_ps = powershell(
        "Get-CimInstance Win32_VideoController | ForEach-Object { "
        "$vram = if ($_.AdapterRAM -gt 0) { [math]::Round($_.AdapterRAM / 1GB, 1) } else { 0 }; "
        "\"$($_.Name)|$($_.Status)|$($_.DriverVersion)|${vram}GB\" "
        "}"
    )
    if gpu_ps and "|" in gpu_ps:
        for idx, line in enumerate(gpu_ps.splitlines(), start=1):
            parts = line.split("|")
            if len(parts) < 4:
                continue
            g_name, g_stat, g_drv, g_vram = [p.strip() for p in parts[:4]]
            g_detail = f"{g_name} (VRAM: {g_vram}, Driver: {g_drv}) — สถานะ: {g_stat}"
            if g_stat == "OK":
                rows.append((f"Graphics (GPU #{idx})", g_detail, "PASS", 1.5, "การ์ดจอและ Driver ทำงานปกติ"))
            else:
                rows.append((f"Graphics (GPU #{idx})", g_detail, "FAIL", 1.5, "พบปัญหาที่การ์ดจอ ตรวจสอบใน Device Manager หรือลง Driver ใหม่"))
    else:
        rows.append(("Graphics (GPU)", "ไม่พบข้อมูลการ์ดจอ", "WARNING", 1.0, "ตรวจสอบ Display Adapters ใน Device Manager"))

    # 5. Battery Health & Cycle Count
    try:
        bat = psutil.sensors_battery()
        if not bat:
            rows.append(("Battery", "เครื่องตั้งโต๊ะ (Desktop PC - ไม่มีแบตเตอรี่)", "PASS", 1.0, "ไม่ต้องตรวจสอบ"))
        else:
            bat_wmi = powershell(
                "$s = Get-CimInstance -Namespace root\\wmi -ClassName BatteryStaticData -ErrorAction SilentlyContinue | Select-Object -First 1; "
                "$f = Get-CimInstance -Namespace root\\wmi -ClassName BatteryFullChargedCapacity -ErrorAction SilentlyContinue | Select-Object -First 1; "
                "$c = Get-CimInstance -Namespace root\\wmi -ClassName BatteryCycleCount -ErrorAction SilentlyContinue | Select-Object -First 1; "
                "if ($s -and $f -and $s.DesignedCapacity -gt 0) { "
                "$pct = [math]::Round(($f.FullChargedCapacity / $s.DesignedCapacity) * 100, 1); "
                "$cyc = if ($c) { $c.CycleCount } else { 'N/A' }; "
                "\"$pct|$($f.FullChargedCapacity)|$($s.DesignedCapacity)|$cyc\" "
                "}"
            )
            chg_txt = f"ไฟคงเหลือ {bat.percent}% ({'กำลังชาร์จ' if bat.power_plugged else 'ใช้ไฟแบต'})"
            if "|" in bat_wmi:
                b_pct, f_cap, d_cap, cyc = [x.strip() for x in bat_wmi.split("|")[:4]]
                hp = float(b_pct)
                cyc_txt = f" | รอบชาร์จ: {cyc} Cycles" if cyc != "N/A" else ""
                b_detail = f"สุขภาพแบต {hp}% ({f_cap}/{d_cap} mWh){cyc_txt} | {chg_txt}"
                if hp >= 75:
                    rows.append(("Battery Health", b_detail, "PASS", 1.5, "แบตเตอรี่ยังเก็บประจุได้ดีมาก"))
                elif hp >= 50:
                    rows.append(("Battery Health", b_detail, "WARNING", 1.5, "แบตเตอรี่เสื่อมตามอายุการใช้งาน (ต่ำกว่า 75%)"))
                else:
                    rows.append(("Battery Health", b_detail, "FAIL", 1.5, "แบตเตอรี่เสื่อมสภาพมาก ควรเปลี่ยนแบตเตอรี่ใหม่"))
            else:
                rows.append(("Battery Health", chg_txt, "PASS", 1.0, "แบตเตอรี่ทำงานปกติ (BIOS ไม่ส่งค่าความจุสูงสุด)"))
    except Exception:
        rows.append(("Battery Health", "ไม่รองรับการอ่านข้อมูลแบตเตอรี่", "PASS", 1.0, "-"))

    # 6. Mainboard, BIOS & TPM 2.0 Readiness
    mb_info = powershell(
        "$mb = Get-CimInstance Win32_BaseBoard | Select-Object -First 1; "
        "$bios = Get-CimInstance Win32_BIOS | Select-Object -First 1; "
        "$tpm = Get-CimInstance -Namespace root\\cimv2\\security\\microsofttpm -ClassName Win32_Tpm -ErrorAction SilentlyContinue | Select-Object -First 1; "
        "$tpmTxt = if ($tpm -and $tpm.IsEnabled_InitialValue) { 'TPM Enabled (' + $tpm.SpecVersion.Split(',')[0] + ')' } else { 'TPM ไม่พบ/ปิดอยู่' }; "
        "\"$($mb.Manufacturer) $($mb.Product)|BIOS: $($bios.SMBIOSBIOSVersion)|$tpmTxt\""
    )
    if "|" in mb_info:
        mb_name, bios_v, tpm_s = [x.strip() for x in mb_info.split("|")[:3]]
        mb_detail = f"{mb_name} | {bios_v} | {tpm_s}"
        if "Enabled" in tpm_s:
            rows.append(("Mainboard & TPM", mb_detail, "PASS", 1.0, "เมนบอร์ดและชิปความปลอดภัย TPM พร้อมใช้งาน"))
        else:
            rows.append(("Mainboard & TPM", mb_detail, "WARNING", 1.0, "TPM ปิดอยู่หรือไม่มี (อาจกระทบการอัปเกรด Windows 11 หรือ BitLocker)"))
    else:
        rows.append(("Mainboard & BIOS", "ไม่สามารถอ่านข้อมูลเมนบอร์ดได้", "WARNING", 1.0, "-"))

    # 7. Network Adapter Hardware
    nic_ps = powershell(
        "Get-NetAdapter -Physical -ErrorAction SilentlyContinue | ForEach-Object { "
        "\"$($_.InterfaceDescription) [$($_.Status) - $($_.LinkSpeed)]\" "
        "}"
    )
    if nic_ps and "ไม่สามารถ" not in nic_ps:
        nics = [n.strip() for n in nic_ps.splitlines() if n.strip()]
        up_nics = [n for n in nics if "[Up" in n]
        nic_detail = " | ".join(nics[:3])
        if up_nics:
            rows.append(("Network Hardware", nic_detail, "PASS", 1.0, "การ์ด LAN/Wi-Fi พร้อมใช้งานและเชื่อมต่ออยู่"))
        else:
            rows.append(("Network Hardware", nic_detail, "WARNING", 1.0, "การ์ดเครือข่ายปกติแต่ยังไม่ได้เชื่อมต่อสาย LAN หรือ Wi-Fi"))
    else:
        rows.append(("Network Hardware", "ไม่พบ Physical Network Adapter", "WARNING", 1.0, "ตรวจสอบ Network Adapters ใน Device Manager"))

    # 8. PnP Hardware Devices Error Check
    pnp_err = powershell(
        "Get-PnpDevice -PresentOnly | Where-Object { $_.Status -ne 'OK' } | Select-Object -ExpandProperty FriendlyName"
    )
    if not pnp_err:
        rows.append(("PnP Devices & Drivers", "อุปกรณ์ฮาร์ดแวร์ทั้งหมดทำงานสมบูรณ์ (0 Errors)", "PASS", 1.5, "ไม่มีอุปกรณ์ที่มีเครื่องหมายตกใจหรือขาด Driver"))
    elif "ไม่สามารถ" in pnp_err:
        rows.append(("PnP Devices & Drivers", pnp_err, "WARNING", 1.5, "ตรวจสอบใน Device Manager"))
    else:
        err_list = ", ".join([x.strip() for x in pnp_err.splitlines() if x.strip()][:5])
        rows.append(("PnP Devices & Drivers", f"พบอุปกรณ์มีปัญหา: {err_list}", "FAIL", 1.5, "เปิด Device Manager เพื่อแก้ไขหรืออัปเดต Driver"))

    mult = {"PASS": 1.0, "WARNING": 0.5, "FAIL": 0.0}
    tot_w = sum(r[3] for r in rows)
    earn_w = sum(r[3] * mult.get(r[2], 0.0) for r in rows)
    score_pct = round((earn_w / tot_w) * 100, 1) if tot_w > 0 else 0.0

    p_cnt = sum(1 for r in rows if r[2] == "PASS")
    w_cnt = sum(1 for r in rows if r[2] == "WARNING")
    f_cnt = sum(1 for r in rows if r[2] == "FAIL")

    return rows, score_pct, p_cnt, w_cnt, f_cnt


# =========================================================
# DETAILED SYSTEM HEALTH CHECK FUNCTIONS
# =========================================================

def check_windows_activation():
    output = powershell(
        "Get-CimInstance SoftwareLicensingProduct | "
        "Where-Object { $_.PartialProductKey -and "
        "$_.Name -like '*Windows*' } | "
        "Select-Object -First 1 -ExpandProperty LicenseStatus"
    )
    if output.strip() == "1":
        return "Activated (ลิขสิทธิ์ถูกต้อง)", "PASS", "พร้อมใช้งานปกติ"
    if output.strip().isdigit():
        return f"License Status Code: {output.strip()}", "WARNING", "ควรตรวจสอบการ Activate Windows"
    return "ไม่สามารถตรวจสอบสถานะได้", "WARNING", "ตรวจสอบในหน้า Settings > Activation"


def check_device_manager():
    output = powershell(
        "Get-PnpDevice -PresentOnly | "
        "Where-Object { $_.Status -ne 'OK' } | "
        "Select-Object -First 10 -ExpandProperty FriendlyName"
    )
    if not output:
        return "อุปกรณ์และ Driver ทำงานปกติทั้งหมด", "PASS", "ไม่ต้องดำเนินการ"
    if "ไม่สามารถ" in output:
        return output, "WARNING", "เปิด Device Manager เพื่อตรวจสอบ"
    devices = ", ".join([line.strip() for line in output.splitlines() if line.strip()])
    return f"พบอุปกรณ์ผิดปกติ: {devices}", "FAIL", "อัปเดตหรือติดตั้ง Driver ใหม่ใน Device Manager"


def check_antivirus():
    output = powershell(
        "$mp = Get-MpComputerStatus; "
        "if ($mp) { \"$($mp.AntivirusEnabled)|$($mp.RealTimeProtectionEnabled)|$($mp.AntivirusSignatureAge)\" }"
    )
    if "|" in output:
        parts = output.split("|")
        av_on = parts[0].strip().lower() == "true"
        rt_on = parts[1].strip().lower() == "true"
        sig_age = parts[2].strip()
        if av_on and rt_on:
            age_num = int(sig_age) if sig_age.isdigit() else 0
            if age_num <= 7:
                return f"เปิดใช้งานเต็มรูปแบบ (ฐานข้อมูลอัปเดต {age_num} วันที่แล้ว)", "PASS", "ระบบป้องกันทำงานปกติ"
            return f"เปิดใช้งาน แต่ฐานข้อมูลเก่า ({age_num} วันที่แล้ว)", "WARNING", "ควรอัปเดต Virus Definitions"
        return "Antivirus หรือ Real-time Protection ปิดอยู่", "FAIL", "เปิดใช้งาน Microsoft Defender ทันที"
    return "ไม่สามารถอ่านสถานะ Antivirus ได้ (อาจใช้ Antivirus อื่น)", "WARNING", "ตรวจสอบโปรแกรม Antivirus ในเครื่อง"


def check_firewall():
    output = powershell(
        "Get-NetFirewallProfile | "
        "ForEach-Object { \"$($_.Name):$($_.Enabled)\" }"
    )
    lines = [x.strip() for x in output.splitlines() if ":" in x]
    if lines:
        disabled = [x.split(":")[0] for x in lines if x.split(":")[1].lower() != "true"]
        if not disabled:
            return "เปิดใช้งานครบทุก Profile (Domain, Private, Public)", "PASS", "ระบบป้องกันเครือข่ายปกติ"
        return f"ปิดอยู่บาง Profile: {', '.join(disabled)}", "WARNING", "เปิดใช้งาน Windows Firewall ให้ครบทุก Profile"
    return "ไม่สามารถตรวจสอบ Firewall ได้", "WARNING", "ตรวจสอบใน Windows Security"


def check_disk_smart():
    output = powershell(
        "Get-PhysicalDisk | ForEach-Object { \"$($_.FriendlyName) [$($_.MediaType)]: $($_.HealthStatus)\" }"
    )
    if not output or "ไม่สามารถ" in output:
        return "ไม่พบข้อมูล Physical Disk S.M.A.R.T.", "WARNING", "ตรวจสอบผ่าน Event Viewer"

    lines = [x.strip() for x in output.splitlines() if x.strip()]
    unhealthy = [x for x in lines if not x.endswith("Healthy")]
    summary = " | ".join(lines)
    if not unhealthy:
        return summary, "PASS", "สุขภาพฮาร์ดดิสก์/SSD ปกติ"
    return summary, "FAIL", "สำรองข้อมูลด่วน! ฮาร์ดดิสก์มีความเสี่ยงเสียหาย"


def check_battery_health():
    try:
        bat = psutil.sensors_battery()
        if not bat:
            return "Desktop PC (ไม่มีแบตเตอรี่)", "PASS", "ไม่ต้องตรวจสอบ"

        output = powershell(
            "$b = Get-CimInstance -Namespace root\\wmi -ClassName BatteryStaticData -ErrorAction SilentlyContinue | Select-Object -First 1; "
            "$f = Get-CimInstance -Namespace root\\wmi -ClassName BatteryFullChargedCapacity -ErrorAction SilentlyContinue | Select-Object -First 1; "
            "if ($b -and $f -and $b.DesignedCapacity -gt 0) { [math]::Round(($f.FullChargedCapacity / $b.DesignedCapacity) * 100, 1) }"
        )
        charge_str = f"ระดับไฟปัจจุบัน {bat.percent}% ({'เสียบชาร์จ' if bat.power_plugged else 'ใช้แบตเตอรี่'})"
        try:
            health_pct = float(output.strip())
            if health_pct >= 75:
                return f"สุขภาพแบต {health_pct}% | {charge_str}", "PASS", "แบตเตอรี่ยังเก็บไฟได้ดี"
            elif health_pct >= 50:
                return f"สุขภาพแบต {health_pct}% (เริ่มเสื่อม) | {charge_str}", "WARNING", "แบตเตอรี่เสื่อมตามอายุ ควรวางแผนเปลี่ยน"
            else:
                return f"สุขภาพแบต {health_pct}% (เสื่อมมาก) | {charge_str}", "FAIL", "ควรเปลี่ยนแบตเตอรี่ใหม่"
        except ValueError:
            return charge_str, "PASS", "อ่านค่าความจุสูงสุดไม่ได้ แต่ใช้งานปกติ"
    except Exception:
        return "ไม่รองรับการอ่านข้อมูลแบตเตอรี่", "PASS", "-"


def check_system_uptime():
    uptime_sec = time.time() - psutil.boot_time()
    days = int(uptime_sec // 86400)
    hours = int((uptime_sec % 86400) // 3600)
    mins = int((uptime_sec % 3600) // 60)
    text = f"เปิดต่อเนื่อง {days} วัน {hours} ชม. {mins} นาที"
    if days < 7:
        return text, "PASS", "ระยะเวลาทำงานเหมาะสม"
    elif days < 14:
        return text, "WARNING", "เปิดเครื่องนานเกิน 7 วัน แนะนำให้ Restart"
    return text, "FAIL", "เปิดเครื่องนานเกิน 14 วัน ควร Restart เพื่อล้างหน่วยความจำ"


def check_windows_update_status():
    output = powershell(
        "(Get-HotFix | Sort-Object InstalledOn -Descending | Select-Object -First 1).InstalledOn.ToString('yyyy-MM-dd')"
    )
    if output and len(output.strip()) == 10:
        try:
            last_date = datetime.strptime(output.strip(), "%Y-%m-%d")
            days_ago = (datetime.now() - last_date).days
            if days_ago <= 45:
                return f"อัปเดตล่าสุดเมื่อ {output.strip()} ({days_ago} วันที่แล้ว)", "PASS", "ระบบได้รับแพตช์สม่ำเสมอ"
            elif days_ago <= 90:
                return f"อัปเดตล่าสุดเมื่อ {output.strip()} ({days_ago} วันที่แล้ว)", "WARNING", "ควรตรวจสอบ Windows Update"
            else:
                return f"ไม่ได้อัปเดตนาน ({output.strip()} - {days_ago} วัน)", "FAIL", "ควรรัน Windows Update เพื่อความปลอดภัย"
        except Exception:
            pass
    return "ไม่สามารถอ่านประวัติ HotFix ล่าสุดได้", "WARNING", "ตรวจสอบใน Windows Update"


def check_critical_events():
    output = powershell(
        "(Get-WinEvent -FilterHashtable @{LogName='System'; Level=1,2; StartTime=(Get-Date).AddHours(-24)} -ErrorAction SilentlyContinue).Count"
    )
    count = int(output.strip()) if output.strip().isdigit() else 0
    if count == 0:
        return "ไม่พบ Critical/Error ใน System Log (24 ชม. ล่าสุด)", "PASS", "ระบบเสถียรดี"
    elif count <= 5:
        return f"พบ System Error {count} รายการ (ใน 24 ชม.)", "WARNING", "เปิด Event Viewer เพื่อดูสาเหตุ"
    return f"พบ System Error จำนวนมาก ({count} รายการใน 24 ชม.)", "FAIL", "ตรวจสอบ Event Viewer > System ด่วน"


def check_network_detail():
    try:
        start_t = time.time()
        socket.gethostbyname("www.microsoft.com")
        dns_ms = round((time.time() - start_t) * 1000)

        ping_out = run_command("ping -n 1 -w 1500 8.8.8.8", timeout=5)
        latency = "N/A"
        for part in ping_out.split():
            if part.lower().startswith("time=") or part.lower().startswith("time<"):
                latency = part.split("=")[-1] if "=" in part else part
                break

        if dns_ms < 500:
            return f"เชื่อมต่อปกติ (DNS: {dns_ms} ms, Ping 8.8.8.8: {latency})", "PASS", "อินเทอร์เน็ตและ DNS ทำงานปกติ"
        return f"เชื่อมต่อได้แต่ตอบสนองช้า (DNS: {dns_ms} ms)", "WARNING", "ตรวจสอบสัญญาณ Wi-Fi/LAN หรือ DNS"
    except Exception:
        return "ไม่สามารถเชื่อมต่ออินเทอร์เน็ตหรือ DNS ได้", "FAIL", "ตรวจสอบสาย LAN / Wi-Fi / IP Config"


def run_detailed_health_check():
    results = []

    cpu = psutil.cpu_percent(interval=1)
    ram = psutil.virtual_memory().percent

    if cpu < 85:
        results.append(("Performance", "CPU Load", f"{cpu}%", "PASS", 1.5, "ประมวลผลปกติ"))
    else:
        results.append(("Performance", "CPU Load", f"{cpu}%", "WARNING", 1.5, "ปิดโปรแกรมที่กิน CPU สูง"))

    if ram < 90:
        results.append(("Performance", "RAM Load", f"{ram}%", "PASS", 1.5, "หน่วยความจำเพียงพอ"))
    else:
        results.append(("Performance", "RAM Load", f"{ram}%", "WARNING", 1.5, "ปิดแท็บหรือโปรแกรมที่ไม่ใช้งาน"))

    disks = get_disk_info()
    if disks:
        for d in disks:
            d_detail = f"ใช้ไป {d['Used %']}% ({d['Used GB']}/{d['Total GB']} GB | ว่าง {d['Free GB']} GB)"
            if d["Used %"] < 80 and d["Free GB"] > 15:
                results.append(("Storage", f"Disk Space ({d['Drive']})", d_detail, "PASS", 1.5, "พื้นที่จัดเก็บเพียงพอ"))
            elif d["Used %"] < 92 and d["Free GB"] > 5:
                results.append(("Storage", f"Disk Space ({d['Drive']})", d_detail, "WARNING", 1.5, "พื้นที่ใกล้เต็ม ควรลบไฟล์ขยะ"))
            else:
                results.append(("Storage", f"Disk Space ({d['Drive']})", d_detail, "FAIL", 1.5, "พื้นที่เหลือน้อยมาก!"))
    else:
        results.append(("Storage", "Disk Space", "ไม่พบข้อมูล Drive", "WARNING", 1.0, "ตรวจสอบใน Disk Management"))

    smart_res, smart_st, smart_rec = check_disk_smart()
    results.append(("Storage", "Disk S.M.A.R.T. Health", smart_res, smart_st, 2.0, smart_rec))

    bat_res, bat_st, bat_rec = check_battery_health()
    results.append(("Hardware", "Battery Health", bat_res, bat_st, 1.0, bat_rec))

    dev_res, dev_st, dev_rec = check_device_manager()
    results.append(("Hardware", "Device & Drivers", dev_res, dev_st, 1.5, dev_rec))

    act_res, act_st, act_rec = check_windows_activation()
    results.append(("OS & System", "Windows Activation", act_res, act_st, 1.5, act_rec))

    up_res, up_st, up_rec = check_system_uptime()
    results.append(("OS & System", "System Uptime", up_res, up_st, 1.0, up_rec))

    upd_res, upd_st, upd_rec = check_windows_update_status()
    results.append(("OS & System", "Windows Update", upd_res, upd_st, 1.0, upd_rec))

    evt_res, evt_st, evt_rec = check_critical_events()
    results.append(("OS & System", "System Stability (Logs)", evt_res, evt_st, 1.0, evt_rec))

    av_res, av_st, av_rec = check_antivirus()
    results.append(("Security", "Antivirus Protection", av_res, av_st, 2.0, av_rec))

    fw_res, fw_st, fw_rec = check_firewall()
    results.append(("Security", "Windows Firewall", fw_res, fw_st, 1.5, fw_rec))

    net_res, net_st, net_rec = check_network_detail()
    results.append(("Network", "Internet & DNS", net_res, net_st, 1.5, net_rec))

    return results


def calculate_detailed_score(results):
    if not results:
        return 0.0, 0, 0, 0

    status_multiplier = {"PASS": 1.0, "WARNING": 0.5, "FAIL": 0.0}
    total_weight = sum(row[4] for row in results)
    earned_weight = sum(row[4] * status_multiplier.get(row[3], 0.0) for row in results)

    pass_count = sum(1 for r in results if r[3] == "PASS")
    warn_count = sum(1 for r in results if r[3] == "WARNING")
    fail_count = sum(1 for r in results if r[3] == "FAIL")

    pct = round((earned_weight / total_weight) * 100, 1) if total_weight > 0 else 0.0
    return pct, pass_count, warn_count, fail_count


class ITCareApp:
    def __init__(self, root):
        self.root = root
        self.root.title(f"{APP_NAME} - IT Support Toolkit v{APP_VERSION}")
        self.root.geometry("1240x790")
        self.root.minsize(1080, 680)
        self.root.configure(bg=BG)

        self.health_results = []
        self.health_score_pct = 0.0
        self.hardware_results = []
        self.hardware_score_pct = 0.0
        self.hardware_inventory = []
        self.system_info = get_system_info()

        self.cpu_history = [0] * 30
        self.ram_history = [0] * 30
        self.net_history = [0] * 30
        self.last_net = psutil.net_io_counters()
        self.last_net_time = time.time()

        self.setup_style()
        self.build_layout()
        self.refresh_dashboard()
        self.update_clock()

        # ดักจับการกดปุ่มปิดหน้าต่าง (X) เพื่อถามยืนยันการถอนการติดตั้งอัตโนมัติ
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)

    def on_closing(self):
        choice = messagebox.askyesnocancel(
            "ออกจากโปรแกรม CheckerPC",
            "คุณใช้งานเสร็จแล้ว ต้องการ 'ถอนการติดตั้ง' โปรแกรมนี้ออกจากเครื่องอัตโนมัติเลยหรือไม่?\n\n"
            "• กด Yes (ใช่)  = ปิดโปรแกรมและถอนการติดตั้งออกจากเครื่องทันที\n"
            "• กด No (ไม่)  = ปิดโปรแกรมเฉยๆ (เก็บโปรแกรมไว้ใช้ครั้งหน้า)\n"
            "• กด Cancel   = ยกเลิกและกลับไปใช้งานต่อ\n\n"
            "* ไฟล์รายงาน CSV / PDF ที่คุณ Export ออกไปไว้แล้วจะไม่ถูกลบ *"
        )
        if choice is True:
            trigger_self_uninstall()
            self.root.destroy()
        elif choice is False:
            self.root.destroy()

    def setup_style(self):
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except Exception:
            pass

        style.configure(
            "Treeview",
            background=WHITE,
            foreground=TEXT,
            rowheight=30,
            fieldbackground=WHITE,
            borderwidth=0,
            font=("Segoe UI", 9)
        )
        style.configure(
            "Treeview.Heading",
            background="#E8EEF8",
            foreground=TEXT,
            font=("Segoe UI", 9, "bold")
        )
        style.configure(
            "TNotebook",
            background=BG,
            borderwidth=0
        )
        style.configure(
            "TNotebook.Tab",
            padding=(14, 9),
            font=("Segoe UI", 10)
        )
        style.configure(
            "TProgressbar",
            thickness=16,
            troughcolor="#E2E8F0",
            background=PRIMARY
        )

    def build_layout(self):
        header = tk.Frame(self.root, bg=WHITE, height=68)
        header.pack(fill="x")
        header.pack_propagate(False)

        tk.Label(
            header, text="CheckerPC",
            font=("Segoe UI", 19, "bold"),
            bg=WHITE, fg=PRIMARY
        ).pack(side="left", padx=(22, 8))

        tk.Label(
            header, text="IT Support & Computer Readiness Toolkit",
            font=("Segoe UI", 10),
            bg=WHITE, fg=MUTED
        ).pack(side="left")

        self.clock_label = tk.Label(
            header, text="",
            font=("Segoe UI", 10),
            bg=WHITE, fg=TEXT
        )
        self.clock_label.pack(side="right", padx=22)

        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill="both", expand=True, padx=16, pady=14)

        self.dashboard_tab = tk.Frame(self.notebook, bg=BG)
        self.performance_tab = tk.Frame(self.notebook, bg=BG)
        self.inventory_tab = tk.Frame(self.notebook, bg=BG)
        self.hardware_tab = tk.Frame(self.notebook, bg=BG)
        self.health_tab = tk.Frame(self.notebook, bg=BG)
        self.prep_tab = tk.Frame(self.notebook, bg=BG)
        self.windows_tab = tk.Frame(self.notebook, bg=BG)
        self.network_tab = tk.Frame(self.notebook, bg=BG)
        self.report_tab = tk.Frame(self.notebook, bg=BG)

        tabs = [
            ("Dashboard", self.dashboard_tab),
            ("Performance", self.performance_tab),
            ("Hardware Spec", self.inventory_tab),
            ("Hardware Health", self.hardware_tab),
            ("System Health", self.health_tab),
            ("Preparation", self.prep_tab),
            ("Windows", self.windows_tab),
            ("Network", self.network_tab),
            ("Report", self.report_tab),
        ]

        for name, tab in tabs:
            self.notebook.add(tab, text=name)

        self.build_dashboard()
        self.build_performance()
        self.build_inventory()
        self.build_hardware()
        self.build_health()
        self.build_preparation()
        self.build_windows()
        self.build_network()
        self.build_report()

    def card(self, parent, title, value="--", subtitle=""):
        frame = tk.Frame(
            parent, bg=WHITE,
            highlightbackground="#E2E8F0",
            highlightthickness=1
        )
        tk.Label(
            frame, text=title,
            bg=WHITE, fg=MUTED,
            font=("Segoe UI", 10)
        ).pack(anchor="w", padx=16, pady=(13, 3))

        value_label = tk.Label(
            frame, text=value,
            bg=WHITE, fg=TEXT,
            font=("Segoe UI", 22, "bold")
        )
        value_label.pack(anchor="w", padx=16)

        sub_label = tk.Label(
            frame, text=subtitle,
            bg=WHITE, fg=MUTED,
            font=("Segoe UI", 9)
        )
        sub_label.pack(anchor="w", padx=16, pady=(2, 13))

        return frame, value_label, sub_label

    def build_dashboard(self):
        tk.Label(
            self.dashboard_tab,
            text="Computer Overview",
            font=("Segoe UI", 18, "bold"),
            bg=BG, fg=TEXT
        ).pack(anchor="w", pady=(5, 14))

        cards = tk.Frame(self.dashboard_tab, bg=BG)
        cards.pack(fill="x")

        self.cpu_card, self.cpu_value, _ = self.card(cards, "CPU Usage")
        self.ram_card, self.ram_value, _ = self.card(cards, "Memory Usage")
        self.disk_card, self.disk_value, _ = self.card(cards, "Disk Usage")
        self.net_card, self.net_value, _ = self.card(cards, "Network")

        for card in (
            self.cpu_card, self.ram_card,
            self.disk_card, self.net_card
        ):
            card.pack(side="left", fill="both", expand=True, padx=(0, 10))

        info = tk.Frame(self.dashboard_tab, bg=WHITE)
        info.pack(fill="both", expand=True, pady=16)

        tk.Label(
            info, text="System Information",
            bg=WHITE, fg=TEXT,
            font=("Segoe UI", 12, "bold")
        ).pack(anchor="w", padx=18, pady=14)

        self.system_text = tk.Text(
            info, height=12, bg=WHITE, fg=TEXT,
            font=("Consolas", 10), relief="flat",
            wrap="word"
        )
        self.system_text.pack(fill="both", expand=True, padx=18, pady=(0, 14))
        self.system_text.insert(
            "1.0",
            "\n".join(f"{k}: {v}" for k, v in self.system_info.items())
        )
        self.system_text.configure(state="disabled")

        actions = tk.Frame(self.dashboard_tab, bg=BG)
        actions.pack(fill="x")

        self.make_button(
            actions, "Check All Hardware Spec",
            self.start_inventory_scan_and_switch
        ).pack(side="left", padx=(0, 8))

        self.make_button(
            actions, "Check Hardware Health",
            self.start_hardware_scan_and_switch
        ).pack(side="left", padx=(0, 8))

        self.make_button(
            actions, "Run Full System Check",
            self.start_health_check_and_switch
        ).pack(side="left", padx=(0, 8))

        self.make_button(
            actions, "Refresh Dashboard",
            self.refresh_dashboard
        ).pack(side="left")

    def build_performance(self):
        tk.Label(
            self.performance_tab,
            text="Realtime Performance Monitor",
            font=("Segoe UI", 18, "bold"),
            bg=BG, fg=TEXT
        ).pack(anchor="w", pady=(5, 12))

        if not GRAPH_AVAILABLE:
            tk.Label(
                self.performance_tab,
                text="กรุณาติดตั้ง matplotlib เพื่อใช้งานกราฟ",
                bg=BG, fg=RED
            ).pack(anchor="w")
            return

        self.figure = Figure(figsize=(9, 5), dpi=100)
        self.ax_cpu = self.figure.add_subplot(311)
        self.ax_ram = self.figure.add_subplot(312)
        self.ax_net = self.figure.add_subplot(313)

        self.figure.tight_layout(pad=2.5)
        self.canvas = FigureCanvasTkAgg(
            self.figure, master=self.performance_tab
        )
        self.canvas.get_tk_widget().pack(
            fill="both", expand=True
        )

    def build_inventory(self):
        tk.Label(
            self.inventory_tab,
            text="Hardware Inventory & Full Specifications",
            font=("Segoe UI", 18, "bold"),
            bg=BG, fg=TEXT
        ).pack(anchor="w", pady=(5, 6))

        tk.Label(
            self.inventory_tab,
            text="ตรวจสอบรายการอุปกรณ์ฮาร์ดแวร์ทั้งหมดที่ติดตั้งอยู่ในเครื่อง (CPU, RAM ราย Slot, Disk ทุกลูก, GPU, Network, Audio, Peripherals)",
            bg=BG, fg=MUTED
        ).pack(anchor="w", pady=(0, 10))

        bar = tk.Frame(self.inventory_tab, bg=BG)
        bar.pack(fill="x", pady=(0, 8))

        self.make_button(
            bar, "Detect All Hardware",
            self.scan_inventory
        ).pack(side="left", padx=(0, 8))

        self.make_button(
            bar, "Export Hardware Spec (CSV)",
            self.export_inventory_csv
        ).pack(side="left")

        self.inv_status_label = tk.Label(
            bar,
            text="กดปุ่ม 'Detect All Hardware' เพื่อสแกนรายการฮาร์ดแวร์ทั้งหมดในเครื่อง",
            bg=BG, fg=PRIMARY,
            font=("Segoe UI", 10, "bold")
        )
        self.inv_status_label.pack(side="left", padx=16)

        self.inventory_tree = self.create_tree(
            self.inventory_tab,
            ("Category", "Hardware Item", "Model / Specification", "Serial / Extra Info"),
            (150, 180, 480, 280)
        )

        inv_detail_box = tk.Frame(self.inventory_tab, bg=WHITE)
        inv_detail_box.pack(fill="x", pady=(4, 0))

        self.inv_detail_label = tk.Label(
            inv_detail_box,
            text="คลิกที่รายการในตารางเพื่อดูรายละเอียดรุ่นและ Serial Number แบบเต็ม",
            bg=WHITE, fg=MUTED,
            font=("Segoe UI", 9),
            anchor="w", padx=12, pady=8, wraplength=1140, justify="left"
        )
        self.inv_detail_label.pack(fill="x")

        self.inventory_tree.bind("<<TreeviewSelect>>", self.on_inv_row_select)

    def on_inv_row_select(self, event):
        selected = self.inventory_tree.selection()
        if not selected:
            return
        values = self.inventory_tree.item(selected[0], "values")
        if len(values) >= 4:
            cat, item, spec, extra = values[:4]
            self.inv_detail_label.configure(
                text=f"[{cat}] {item} — {spec}  |  {extra}",
                fg=TEXT
            )

    def start_inventory_scan_and_switch(self):
        self.notebook.select(self.inventory_tab)
        self.scan_inventory()

    def scan_inventory(self):
        self.inv_status_label.configure(
            text="กำลังสแกนรายการฮาร์ดแวร์ทั้งหมดในเครื่อง...",
            fg=ORANGE
        )
        self.inventory_tree.delete(*self.inventory_tree.get_children())
        self.inventory_tree.insert(
            "", "end",
            values=("Scanning", "Hardware Inventory", "กำลังอ่านข้อมูลชิ้นส่วนอุปกรณ์ทั้งหมด กรุณารอสักครู่...", "-")
        )
        self.root.update_idletasks()

        def worker():
            items = get_full_hardware_inventory()
            self.root.after(0, lambda: self.show_inventory(items))

        threading.Thread(target=worker, daemon=True).start()

    def show_inventory(self, items):
        self.hardware_inventory = items
        self.inventory_tree.delete(*self.inventory_tree.get_children())

        for cat, item, spec, extra in items:
            self.inventory_tree.insert(
                "", "end",
                values=(cat, item, spec, extra)
            )

        self.inv_status_label.configure(
            text=f"ตรวจพบรายการฮาร์ดแวร์ทั้งหมด {len(items)} รายการ",
            fg=GREEN
        )

    def export_inventory_csv(self):
        if not self.hardware_inventory:
            messagebox.showwarning("No Data", "กรุณากด 'Detect All Hardware' ก่อน Export")
            return

        path = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv")],
            initialfile="CheckerPC-Hardware-Inventory.csv"
        )
        if not path:
            return

        try:
            with open(path, "w", newline="", encoding="utf-8-sig") as file:
                writer = csv.writer(file)
                writer.writerow(["CheckerPC - Hardware Inventory"])
                writer.writerow(["Computer", socket.gethostname()])
                writer.writerow(["Generated", datetime.now().strftime("%Y-%m-%d %H:%M:%S")])
                writer.writerow([])
                writer.writerow(["Category", "Hardware Item", "Model / Specification", "Serial / Extra Info"])
                for row in self.hardware_inventory:
                    writer.writerow(row)

            messagebox.showinfo("Export Success", "บันทึกรายการ Hardware เรียบร้อยแล้ว")
        except Exception as exc:
            messagebox.showerror("Export Error", str(exc))

    def build_hardware(self):
        tk.Label(
            self.hardware_tab,
            text="Hardware Health & Readiness Diagnostic",
            font=("Segoe UI", 18, "bold"),
            bg=BG, fg=TEXT
        ).pack(anchor="w", pady=(5, 10))

        hw_summary = tk.Frame(
            self.hardware_tab, bg=WHITE,
            highlightbackground="#E2E8F0",
            highlightthickness=1
        )
        hw_summary.pack(fill="x", pady=(0, 10))

        left_hw = tk.Frame(hw_summary, bg=WHITE)
        left_hw.pack(side="left", fill="both", expand=True, padx=18, pady=14)

        self.hw_score_label = tk.Label(
            left_hw,
            text="ความพร้อม Hardware (Hardware Health): -- %",
            font=("Segoe UI", 19, "bold"),
            bg=WHITE, fg=PRIMARY
        )
        self.hw_score_label.pack(anchor="w")

        self.hw_verdict_label = tk.Label(
            left_hw,
            text="กดปุ่ม 'Scan Hardware Health' เพื่อตรวจเช็กสภาพ CPU, RAM, SSD/HDD S.M.A.R.T., GPU, Battery และเมนบอร์ด",
            font=("Segoe UI", 10),
            bg=WHITE, fg=MUTED
        )
        self.hw_verdict_label.pack(anchor="w", pady=(4, 8))

        self.hw_bar = ttk.Progressbar(
            left_hw, orient="horizontal", length=420, mode="determinate", maximum=100
        )
        self.hw_bar.pack(anchor="w")

        self.hw_counts_label = tk.Label(
            left_hw,
            text="ปกติ (PASS): -  |  เฝ้าระวัง (WARNING): -  |  ผิดปกติ (FAIL): -",
            font=("Segoe UI", 9, "bold"),
            bg=WHITE, fg=TEXT
        )
        self.hw_counts_label.pack(anchor="w", pady=(6, 0))

        right_hw = tk.Frame(hw_summary, bg=WHITE)
        right_hw.pack(side="right", padx=18, pady=14)

        self.make_button(
            right_hw, "Scan Hardware Health",
            self.scan_hardware
        ).pack()

        self.hardware_tree = self.create_tree(
            self.hardware_tab,
            ("Component", "Specification & Health Status", "Status", "Recommendation"),
            (170, 500, 90, 320)
        )

        self.hardware_tree.tag_configure("PASS", foreground=GREEN)
        self.hardware_tree.tag_configure("WARNING", foreground=ORANGE)
        self.hardware_tree.tag_configure("FAIL", foreground=RED)

        hw_detail_box = tk.Frame(self.hardware_tab, bg=WHITE)
        hw_detail_box.pack(fill="x", pady=(4, 0))

        self.hw_detail_label = tk.Label(
            hw_detail_box,
            text="คลิกที่รายการ Hardware ในตารางเพื่อดูรายละเอียดสเปกและคำแนะนำฉบับเต็ม",
            bg=WHITE, fg=MUTED,
            font=("Segoe UI", 9),
            anchor="w", padx=12, pady=8, wraplength=1120, justify="left"
        )
        self.hw_detail_label.pack(fill="x")

        self.hardware_tree.bind("<<TreeviewSelect>>", self.on_hw_row_select)

    def on_hw_row_select(self, event):
        selected = self.hardware_tree.selection()
        if not selected:
            return
        values = self.hardware_tree.item(selected[0], "values")
        if len(values) >= 4:
            comp, detail, status, rec = values[:4]
            self.hw_detail_label.configure(
                text=f"[{comp}] ({status}) — {detail}  |  คำแนะนำ: {rec}",
                fg=TEXT
            )

    def start_hardware_scan_and_switch(self):
        self.notebook.select(self.hardware_tab)
        self.scan_hardware()

    def scan_hardware(self):
        self.hw_score_label.configure(
            text="กำลังตรวจเช็กสภาพ Hardware เชิงลึก...",
            fg=PRIMARY
        )
        self.hw_verdict_label.configure(
            text="กำลังอ่านค่าเซนเซอร์ อุณหภูมิ S.M.A.R.T. ของดิสก์, แบตเตอรี่, GPU และสถานะ Driver..."
        )
        self.hw_bar["value"] = 0

        self.hardware_tree.delete(*self.hardware_tree.get_children())
        self.hardware_tree.insert(
            "", "end",
            values=("Hardware Scanner", "กำลังตรวจสอบชิ้นส่วนฮาร์ดแวร์ทั้งหมด กรุณารอสักครู่...", "RUNNING", "-")
        )
        self.root.update_idletasks()

        def worker():
            rows, score_pct, p_cnt, w_cnt, f_cnt = run_hardware_health_scan()
            self.root.after(
                0, lambda: self.show_hardware(rows, score_pct, p_cnt, w_cnt, f_cnt)
            )

        threading.Thread(target=worker, daemon=True).start()

    def show_hardware(self, rows, score_pct, p_cnt, w_cnt, f_cnt):
        self.hardware_results = rows
        self.hardware_score_pct = score_pct
        self.hardware_tree.delete(*self.hardware_tree.get_children())

        for comp, detail, status, weight, advice in rows:
            self.hardware_tree.insert(
                "", "end",
                values=(comp, detail, status, advice),
                tags=(status,)
            )

        self.hw_bar["value"] = score_pct
        self.hw_counts_label.configure(
            text=f"ปกติ (PASS): {p_cnt}   |   เฝ้าระวัง (WARNING): {w_cnt}   |   ผิดปกติ (FAIL): {f_cnt}"
        )

        if score_pct >= 85 and f_cnt == 0:
            color = GREEN
            verdict = "สภาพ Hardware: ดีเยี่ยม (Healthy) — ชิ้นส่วนฮาร์ดแวร์ทั้งหมดพร้อมใช้งานเต็มประสิทธิภาพ"
        elif score_pct >= 70:
            color = ORANGE
            verdict = "สภาพ Hardware: ปานกลาง (Fair) — ใช้งานได้แต่อาจมีบางชิ้นส่วนเริ่มเสื่อมหรือควรอัปเกรด"
        else:
            color = RED
            verdict = "สภาพ Hardware: เสี่ยง/ชำรุด (Critical) — พบฮาร์ดแวร์ผิดปกติหรือเสื่อมสภาพ ควรตรวจสอบแก้ไขด่วน"

        self.hw_score_label.configure(
            text=f"ความพร้อม Hardware (Hardware Health): {score_pct}%",
            fg=color
        )
        self.hw_verdict_label.configure(
            text=verdict,
            fg=color
        )

    def build_health(self):
        tk.Label(
            self.health_tab,
            text="Deep System Health & Readiness Check",
            font=("Segoe UI", 18, "bold"),
            bg=BG, fg=TEXT
        ).pack(anchor="w", pady=(5, 10))

        summary_card = tk.Frame(
            self.health_tab, bg=WHITE,
            highlightbackground="#E2E8F0",
            highlightthickness=1
        )
        summary_card.pack(fill="x", pady=(0, 10))

        left_box = tk.Frame(summary_card, bg=WHITE)
        left_box.pack(side="left", fill="both", expand=True, padx=18, pady=14)

        self.score_label = tk.Label(
            left_box,
            text="ความพร้อมใช้งานระบบรวม (System Readiness): -- %",
            font=("Segoe UI", 19, "bold"),
            bg=WHITE, fg=PRIMARY
        )
        self.score_label.pack(anchor="w")

        self.readiness_verdict_label = tk.Label(
            left_box,
            text="กดปุ่ม 'Start Deep Check' เพื่อตรวจสอบสุขภาพและประเมินความพร้อมเครื่องอย่างละเอียด",
            font=("Segoe UI", 10),
            bg=WHITE, fg=MUTED
        )
        self.readiness_verdict_label.pack(anchor="w", pady=(4, 8))

        self.readiness_bar = ttk.Progressbar(
            left_box, orient="horizontal", length=420, mode="determinate", maximum=100
        )
        self.readiness_bar.pack(anchor="w")

        self.health_counts_label = tk.Label(
            left_box,
            text="ผ่านเกณฑ์ (PASS): -  |  ควรเฝ้าระวัง (WARNING): -  |  พบปัญหา (FAIL): -",
            font=("Segoe UI", 9, "bold"),
            bg=WHITE, fg=TEXT
        )
        self.health_counts_label.pack(anchor="w", pady=(6, 0))

        right_box = tk.Frame(summary_card, bg=WHITE)
        right_box.pack(side="right", padx=18, pady=14)

        self.make_button(
            right_box, "Start Deep Check",
            self.start_health_check
        ).pack()

        self.health_tree = self.create_tree(
            self.health_tab,
            ("Category", "Check Item", "Detailed Result", "Status", "Recommendation"),
            (110, 180, 410, 90, 290)
        )

        self.health_tree.tag_configure("PASS", foreground=GREEN)
        self.health_tree.tag_configure("WARNING", foreground=ORANGE)
        self.health_tree.tag_configure("FAIL", foreground=RED)

        detail_frame = tk.Frame(self.health_tab, bg=WHITE)
        detail_frame.pack(fill="x", pady=(4, 0))

        self.health_detail_label = tk.Label(
            detail_frame,
            text="คลิกที่รายการในตารางเพื่อดูรายละเอียดและคำแนะนำฉบับเต็ม",
            bg=WHITE, fg=MUTED,
            font=("Segoe UI", 9),
            anchor="w", padx=12, pady=8, wraplength=1120, justify="left"
        )
        self.health_detail_label.pack(fill="x")

        self.health_tree.bind("<<TreeviewSelect>>", self.on_health_row_select)

    def on_health_row_select(self, event):
        selected = self.health_tree.selection()
        if not selected:
            return
        values = self.health_tree.item(selected[0], "values")
        if len(values) >= 5:
            cat, item, detail, status, rec = values[:5]
            self.health_detail_label.configure(
                text=f"[{cat}] {item} ({status}) — รายละเอียด: {detail} | คำแนะนำ: {rec}",
                fg=TEXT
            )

    def start_health_check_and_switch(self):
        self.notebook.select(self.health_tab)
        self.start_health_check()

    def build_preparation(self):
        tk.Label(
            self.prep_tab,
            text="Computer Preparation",
            font=("Segoe UI", 18, "bold"),
            bg=BG, fg=TEXT
        ).pack(anchor="w", pady=(5, 12))

        tk.Label(
            self.prep_tab,
            text="เลือกเครื่องมือที่ต้องการใช้งาน โปรดตรวจสอบข้อมูลก่อนดำเนินการ",
            bg=BG, fg=MUTED
        ).pack(anchor="w", pady=(0, 15))

        actions = [
            ("Clean Temporary Files", self.clean_temp),
            ("Flush DNS", self.flush_dns),
            ("Open Windows Update", self.open_windows_update),
            ("Open Device Manager", self.open_device_manager),
            ("Open Event Viewer", self.open_event_viewer),
            ("Open Disk Management", self.open_disk_management),
            ("Run SFC Scan", self.run_sfc),
            ("Run DISM Restore Health", self.run_dism),
        ]

        for label, callback in actions:
            self.make_button(
                self.prep_tab, label, callback, width=32
            ).pack(anchor="w", pady=5)

    def build_windows(self):
        tk.Label(
            self.windows_tab,
            text="Windows Information",
            font=("Segoe UI", 18, "bold"),
            bg=BG, fg=TEXT
        ).pack(anchor="w", pady=(5, 12))

        self.activation_label = tk.Label(
            self.windows_tab,
            text="Activation Status: ยังไม่ได้ตรวจสอบ",
            bg=WHITE, fg=TEXT,
            font=("Segoe UI", 13, "bold"),
            padx=18, pady=18
        )
        self.activation_label.pack(fill="x", pady=5)

        self.make_button(
            self.windows_tab,
            "Check Windows Activation",
            self.check_activation_ui
        ).pack(anchor="w", pady=8)

        self.make_button(
            self.windows_tab,
            "Open Windows Activation Settings",
            lambda: self.open_uri("ms-settings:activation")
        ).pack(anchor="w", pady=5)

        self.make_button(
            self.windows_tab,
            "Open Windows Update Settings",
            lambda: self.open_uri("ms-settings:windowsupdate")
        ).pack(anchor="w", pady=5)

    def build_network(self):
        tk.Label(
            self.network_tab,
            text="Network Tools",
            font=("Segoe UI", 18, "bold"),
            bg=BG, fg=TEXT
        ).pack(anchor="w", pady=(5, 12))

        self.network_result = tk.Text(
            self.network_tab, height=18,
            font=("Consolas", 10),
            bg=WHITE, fg=TEXT, relief="flat"
        )
        self.network_result.pack(fill="both", expand=True, pady=8)

        row = tk.Frame(self.network_tab, bg=BG)
        row.pack(fill="x")

        self.make_button(
            row, "Show IP Configuration",
            self.show_ip_config
        ).pack(side="left", padx=(0, 8))

        self.make_button(
            row, "Ping Microsoft",
            self.ping_test
        ).pack(side="left", padx=(0, 8))

        self.make_button(
            row, "Flush DNS",
            self.flush_dns
        ).pack(side="left")

    def build_report(self):
        tk.Label(
            self.report_tab,
            text="Report Center",
            font=("Segoe UI", 18, "bold"),
            bg=BG, fg=TEXT
        ).pack(anchor="w", pady=(5, 12))

        tk.Label(
            self.report_tab,
            text="Export ข้อมูลเครื่อง รายการ Hardware สุขภาพอุปกรณ์ และผลการตรวจสอบระบบแบบละเอียด",
            bg=BG, fg=MUTED
        ).pack(anchor="w", pady=(0, 15))

        self.make_button(
            self.report_tab, "Export PDF Report",
            self.export_pdf
        ).pack(anchor="w", pady=5)

        self.make_button(
            self.report_tab, "Export CSV Report",
            self.export_csv
        ).pack(anchor="w", pady=5)

    def make_button(self, parent, text, command, width=None):
        return tk.Button(
            parent, text=text, command=command,
            bg=PRIMARY, fg=WHITE,
            activebackground="#1D4ED8",
            activeforeground=WHITE,
            relief="flat", cursor="hand2",
            font=("Segoe UI", 9, "bold"),
            padx=15, pady=9, width=width
        )

    def create_tree(self, parent, columns, widths):
        wrapper = tk.Frame(parent, bg=WHITE)
        wrapper.pack(fill="both", expand=True, pady=8)

        tree = ttk.Treeview(
            wrapper, columns=columns,
            show="headings"
        )

        for col, width in zip(columns, widths):
            tree.heading(col, text=col)
            tree.column(col, width=width, anchor="w")

        scrollbar = ttk.Scrollbar(
            wrapper, orient="vertical",
            command=tree.yview
        )
        tree.configure(yscrollcommand=scrollbar.set)

        tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        return tree

    def refresh_dashboard(self):
        try:
            cpu = psutil.cpu_percent(interval=None)
            ram = psutil.virtual_memory().percent

            disk = psutil.disk_usage(
                os.environ.get("SystemDrive", "C:") + "\\"
            ).percent

            net = psutil.net_io_counters()
            now = time.time()
            elapsed = max(now - self.last_net_time, 0.1)
            sent = (net.bytes_sent - self.last_net.bytes_sent) / elapsed
            recv = (net.bytes_recv - self.last_net.bytes_recv) / elapsed

            self.last_net = net
            self.last_net_time = now

            self.cpu_value.configure(text=f"{cpu:.0f}%")
            self.ram_value.configure(text=f"{ram:.0f}%")
            self.disk_value.configure(text=f"{disk:.0f}%")
            self.net_value.configure(
                text=f"↓ {recv / 1024:.0f} KB/s"
            )

            self.cpu_history.append(cpu)
            self.ram_history.append(ram)
            self.net_history.append((recv + sent) / 1024)

            self.cpu_history = self.cpu_history[-30:]
            self.ram_history = self.ram_history[-30:]
            self.net_history = self.net_history[-30:]

            if GRAPH_AVAILABLE and hasattr(self, "canvas"):
                self.update_graphs()

        except Exception as exc:
            print("Dashboard refresh error:", exc)

        self.root.after(1000, self.refresh_dashboard)

    def update_graphs(self):
        x = list(range(len(self.cpu_history)))

        self.ax_cpu.clear()
        self.ax_ram.clear()
        self.ax_net.clear()

        self.ax_cpu.plot(x, self.cpu_history)
        self.ax_cpu.set_title("CPU Usage (%)")
        self.ax_cpu.set_ylim(0, 100)
        self.ax_cpu.grid(True, alpha=0.2)

        self.ax_ram.plot(x, self.ram_history)
        self.ax_ram.set_title("RAM Usage (%)")
        self.ax_ram.set_ylim(0, 100)
        self.ax_ram.grid(True, alpha=0.2)

        self.ax_net.plot(x, self.net_history)
        self.ax_net.set_title("Network Throughput (KB/s)")
        self.ax_net.grid(True, alpha=0.2)

        self.figure.tight_layout(pad=2)
        self.canvas.draw_idle()

    def start_health_check(self):
        self.score_label.configure(
            text="กำลังวิเคราะห์สุขภาพระบบอย่างละเอียด...",
            fg=PRIMARY
        )
        self.readiness_verdict_label.configure(
            text="กำลังตรวจสอบ Hardware, Storage S.M.A.R.T., Battery, OS Logs, Security และ Network..."
        )
        self.readiness_bar["value"] = 0
        self.make_health_loading()

        def worker():
            results = run_detailed_health_check()
            pct, p_cnt, w_cnt, f_cnt = calculate_detailed_score(results)
            self.root.after(
                0, lambda: self.show_health_results(results, pct, p_cnt, w_cnt, f_cnt)
            )

        threading.Thread(target=worker, daemon=True).start()

    def make_health_loading(self):
        self.health_tree.delete(*self.health_tree.get_children())
        self.health_tree.insert(
            "", "end",
            values=("System", "Deep Health Check", "กำลังตรวจสอบข้อมูลเชิงลึก กรุณารอสักครู่...", "RUNNING", "-")
        )

    def show_health_results(self, results, pct, p_cnt, w_cnt, f_cnt):
        self.health_results = results
        self.health_score_pct = pct
        self.health_tree.delete(*self.health_tree.get_children())

        for cat, name, detail, status, weight, rec in results:
            self.health_tree.insert(
                "", "end",
                values=(cat, name, detail, status, rec),
                tags=(status,)
            )

        self.readiness_bar["value"] = pct
        self.health_counts_label.configure(
            text=f"ผ่านเกณฑ์ (PASS): {p_cnt}   |   ควรเฝ้าระวัง (WARNING): {w_cnt}   |   พบปัญหา (FAIL): {f_cnt}"
        )

        if pct >= 85 and f_cnt == 0:
            color = GREEN
            verdict = "สถานะ: พร้อมใช้งานดีเยี่ยม (Excellent) — เครื่องสมบูรณ์พร้อมปฏิบัติงาน"
        elif pct >= 70:
            color = ORANGE
            verdict = "สถานะ: พร้อมใช้งาน (Fair) — ใช้งานได้แต่อาจมีบางจุดที่ควรปรับปรุงตามคำแนะนำ"
        else:
            color = RED
            verdict = "สถานะ: ไม่พร้อมใช้งาน / ต้องแก้ไขด่วน (Critical) — พบปัญหาสำคัญที่กระทบต่อการทำงาน"

        self.score_label.configure(
            text=f"ความพร้อมใช้งานระบบรวม (System Readiness): {pct}%",
            fg=color
        )
        self.readiness_verdict_label.configure(
            text=verdict,
            fg=color
        )

    def clean_temp(self):
        if not messagebox.askyesno(
            "Confirm",
            "ต้องการลบไฟล์ชั่วคราวของ Windows และ User หรือไม่?"
        ):
            return

        folders = [
            tempfile.gettempdir(),
            os.path.join(os.environ.get("WINDIR", "C:\\Windows"), "Temp")
        ]

        deleted = 0
        errors = 0

        for folder in folders:
            if not os.path.isdir(folder):
                continue
            for root, dirs, files in os.walk(folder):
                for filename in files:
                    path = os.path.join(root, filename)
                    try:
                        os.remove(path)
                        deleted += 1
                    except OSError:
                        errors += 1

        messagebox.showinfo(
            "Clean Temporary Files",
            f"ลบไฟล์ได้ {deleted} รายการ\n"
            f"ไฟล์ที่ไม่สามารถลบได้ {errors} รายการ"
        )

    def flush_dns(self):
        result = run_command("ipconfig /flushdns")
        messagebox.showinfo("Flush DNS", result or "ดำเนินการแล้ว")

    def open_windows_update(self):
        self.open_uri("ms-settings:windowsupdate")

    def open_device_manager(self):
        run_command("devmgmt.msc")

    def open_event_viewer(self):
        run_command("eventvwr.msc")

    def open_disk_management(self):
        run_command("diskmgmt.msc")

    def run_sfc(self):
        if messagebox.askyesno(
            "Run SFC",
            "ต้องการเปิด Command Prompt เพื่อรัน SFC /scannow หรือไม่?"
        ):
            subprocess.Popen(
                ["cmd", "/k", "sfc", "/scannow"],
                creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0)
            )

    def run_dism(self):
        if messagebox.askyesno(
            "Run DISM",
            "ต้องการเปิด Command Prompt เพื่อรัน DISM หรือไม่?"
        ):
            subprocess.Popen(
                ["cmd", "/k", "DISM", "/Online",
                 "/Cleanup-Image", "/RestoreHealth"],
                creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0)
            )

    def check_activation_ui(self):
        status, result, _ = check_windows_activation()
        self.activation_label.configure(
            text=f"Activation Status: {status}",
            fg=GREEN if result == "PASS" else ORANGE
        )

    def open_uri(self, uri):
        try:
            os.startfile(uri)
        except Exception as exc:
            messagebox.showerror("Error", str(exc))

    def show_ip_config(self):
        output = run_command("ipconfig /all")
        self.network_result.delete("1.0", "end")
        self.network_result.insert("1.0", output)

    def ping_test(self):
        output = run_command("ping -n 4 www.microsoft.com", timeout=15)
        self.network_result.delete("1.0", "end")
        self.network_result.insert("1.0", output)

    def export_csv(self):
        path = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv")],
            initialfile="CheckerPC-Report.csv"
        )
        if not path:
            return

        try:
            with open(path, "w", newline="", encoding="utf-8-sig") as file:
                writer = csv.writer(file)
                writer.writerow(["CheckerPC Detailed Report"])
                writer.writerow(["Generated", datetime.now().isoformat()])
                writer.writerow(["Hardware Health Score", f"{self.hardware_score_pct}%"])
                writer.writerow(["System Readiness Score", f"{self.health_score_pct}%"])
                writer.writerow([])
                writer.writerow(["System Information"])
                writer.writerow(["Item", "Value"])

                for key, value in get_system_info().items():
                    writer.writerow([key, value])

                writer.writerow([])
                writer.writerow(["Hardware Inventory (Installed Devices)"])
                writer.writerow(["Category", "Hardware Item", "Model / Specification", "Serial / Extra Info"])

                for row in self.hardware_inventory:
                    writer.writerow(row)

                writer.writerow([])
                writer.writerow(["Hardware Health & Diagnostic"])
                writer.writerow(["Component", "Specification & Health Status", "Status", "Recommendation"])

                for row in self.hardware_results:
                    writer.writerow([row[0], row[1], row[2], row[4]])

                writer.writerow([])
                writer.writerow(["Deep System Health Check"])
                writer.writerow(["Category", "Check Item", "Detailed Result", "Status", "Recommendation"])

                for row in self.health_results:
                    writer.writerow([row[0], row[1], row[2], row[3], row[5]])

            messagebox.showinfo("Export CSV", "บันทึกรายงานเรียบร้อยแล้ว")
        except Exception as exc:
            messagebox.showerror("Export Error", str(exc))

    def export_pdf(self):
        if not PDF_AVAILABLE:
            messagebox.showerror(
                "Missing Library",
                "กรุณาติดตั้ง reportlab ก่อนใช้งาน PDF"
            )
            return

        path = filedialog.asksaveasfilename(
            defaultextension=".pdf",
            filetypes=[("PDF files", "*.pdf")],
            initialfile="CheckerPC-Report.pdf"
        )
        if not path:
            return

        try:
            doc = SimpleDocTemplate(
                path, pagesize=A4,
                rightMargin=36, leftMargin=36,
                topMargin=36, bottomMargin=36
            )
            styles = getSampleStyleSheet()
            story = []

            story.append(Paragraph("CheckerPC - Computer & Hardware Readiness Report", styles["Title"]))
            story.append(Paragraph(
                f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} | "
                f"Hardware Health: {self.hardware_score_pct}% | "
                f"System Readiness: {self.health_score_pct}%",
                styles["Normal"]
            ))
            story.append(Spacer(1, 14))

            story.append(Paragraph("System Information", styles["Heading2"]))
            system_rows = [["Item", "Value"]]
            system_rows += [
                [str(k), str(v)]
                for k, v in get_system_info().items()
            ]

            table = Table(system_rows, colWidths=[150, 350])
            table.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2563EB")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1),
                 [colors.white, colors.HexColor("#F1F5F9")]),
            ]))
            story.append(table)
            story.append(Spacer(1, 14))

            if self.hardware_inventory:
                story.append(Paragraph("Hardware Inventory", styles["Heading2"]))
                inv_rows = [["Category", "Item", "Specification", "Serial / Info"]]
                inv_rows += [
                    [str(r[0]), str(r[1]), str(r[2]), str(r[3])]
                    for r in self.hardware_inventory
                ]
                table = Table(inv_rows, colWidths=[80, 100, 200, 120])
                table.setStyle(TableStyle([
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2563EB")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]))
                story.append(table)
                story.append(Spacer(1, 14))

            if self.hardware_results:
                story.append(Paragraph("Hardware Health Diagnostic", styles["Heading2"]))
                hardware_rows = [["Component", "Specification & Health Status", "Status"]]
                hardware_rows += [
                    [str(r[0]), str(r[1]), str(r[2])]
                    for r in self.hardware_results
                ]
                table = Table(hardware_rows, colWidths=[110, 330, 60])
                table.setStyle(TableStyle([
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2563EB")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]))
                story.append(table)
                story.append(Spacer(1, 14))

            if self.health_results:
                story.append(Paragraph("Deep System Health Results", styles["Heading2"]))
                health_rows = [["Category", "Check Item", "Result", "Status"]]
                health_rows += [
                    [str(r[0]), str(r[1]), str(r[2]), str(r[3])]
                    for r in self.health_results
                ]
                table = Table(health_rows, colWidths=[80, 120, 240, 60])
                table.setStyle(TableStyle([
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2563EB")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]))
                story.append(table)

            doc.build(story)
            messagebox.showinfo("Export PDF", "บันทึก PDF เรียบร้อยแล้ว")

        except Exception as exc:
            messagebox.showerror("PDF Error", str(exc))

    def update_clock(self):
        self.clock_label.configure(
            text=datetime.now().strftime("%d/%m/%Y  %H:%M:%S")
        )
        self.root.after(1000, self.update_clock)


def main():
    if platform.system() != "Windows":
        messagebox.showwarning(
            "Platform Warning",
            "โปรแกรมนี้ออกแบบมาสำหรับ Windows 10/11"
        )

    # ขอสิทธิ์ Administrator อัตโนมัติเมื่อเปิดไฟล์ .exe เพื่อให้ตรวจสอบ S.M.A.R.T. และถอนการติดตั้งได้สมบูรณ์
    if getattr(sys, "frozen", False) and not is_admin():
        try:
            ctypes.windll.shell32.ShellExecuteW(
                None, "runas", sys.executable, " ".join(sys.argv[1:]), None, 1
            )
            return
        except Exception:
            pass

    root = tk.Tk()
    app = ITCareApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()