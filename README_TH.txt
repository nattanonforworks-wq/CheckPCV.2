IT CARE - COMPUTER HEALTH CHECK & PREPARATION
เวอร์ชัน 1.0.0 | Windows 10/11 | ใช้งานผ่าน Visual Studio Code ได้

เริ่มต้นใช้งาน
1) แตกไฟล์ ZIP ไปยังโฟลเดอร์ที่ต้องการ เช่น C:\IT-Care
2) ติดตั้ง Python 3.10 หรือใหม่กว่า (เลือก Add Python to PATH)
3) เปิดโฟลเดอร์ IT-Care ด้วย Visual Studio Code
4) ดับเบิลคลิก install.bat เพื่อติดตั้งไลบรารี
5) ดับเบิลคลิก run.bat เพื่อเปิดโปรแกรม
   หรือเปิด Terminal ใน VS Code แล้วรัน:
   .venv\Scripts\python.exe main.py

สร้างไฟล์ EXE
1) ใช้ Windows และรัน install.bat ให้เสร็จก่อน
2) ดับเบิลคลิก build_exe.bat
3) ไฟล์โปรแกรมจะอยู่ที่ dist\IT-Care.exe
4) นำ IT-Care.exe ไปใช้งานบนเครื่อง Windows ที่รองรับได้

หมายเหตุสำคัญ
- ไฟล์ EXE ต้อง Build บน Windows; ZIP นี้มี Source Code เต็มและสคริปต์ Build ให้แล้ว
- งาน SFC, DISM, Renew IP และ Restore Point ต้องใช้สิทธิ์ Administrator ตามที่โปรแกรมแจ้ง
- การล้าง Temporary Files จะลบเฉพาะโฟลเดอร์ Temp ไม่ลบ Downloads หรือเอกสารส่วนตัว
- โปรแกรมไม่ได้ติดตั้ง Windows Update หรือ Driver ให้อัตโนมัติ เพื่อป้องกันการเปลี่ยนแปลงที่ไม่เหมาะสม
- ค่า Disk Health ขึ้นอยู่กับความสามารถของ Windows/ไดรเวอร์/อุปกรณ์
- ตรวจสอบผลและสำรองข้อมูลก่อนดำเนินการซ่อมแซมทุกครั้ง

โครงสร้าง
IT-Care-Computer-Toolkit/
  main.py
  requirements.txt
  install.bat
  run.bat
  build_exe.bat
  README_TH.txt

การแก้ไขปัญหา
- หากคำสั่ง py ใช้ไม่ได้ ให้ติดตั้ง Python ใหม่และเลือก Add Python to PATH
- หากเปิดโปรแกรมแล้วแจ้งว่าไม่มี psutil ให้รัน install.bat อีกครั้ง
- หากต้องการใช้ SFC/DISM ให้คลิกขวาโปรแกรมหรือ Terminal แล้วเลือก Run as administrator


TROUBLESHOOTING UPDATE
- The .bat files are now ASCII-only to avoid Thai text encoding problems in CMD.
- Delete the .venv folder if a previous installation was interrupted, then run install.bat again.
- If Python is not found, install Python 3.10+ and enable Add Python to PATH.
- Keep the extracted project folder in a normal writable location, e.g. C:\IT-Care.
