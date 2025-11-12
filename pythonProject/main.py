import sqlite3
import requests
from tkinter import *
from tkinter import messagebox, ttk
from PIL import Image, ImageTk
from io import BytesIO
from datetime import datetime, timedelta
import re
import yagmail
from twilio.rest import Client

conn = sqlite3.connect('library.db')
cursor = conn.cursor()

cursor.execute('''
CREATE TABLE IF NOT EXISTS Books (
    book_id INTEGER PRIMARY KEY AUTOINCREMENT,
    isbn TEXT UNIQUE,
    title TEXT,
    author TEXT,
    publisher TEXT,
    publication_year INTEGER,
    category TEXT,
    description TEXT,
    cover_image_url TEXT,
    page_count INTEGER,
    language TEXT,
    total_copies INTEGER,
    available_copies INTEGER,
    shelf_location TEXT
)
''')

cursor.execute('''
CREATE TABLE IF NOT EXISTS Members (
    member_id INTEGER PRIMARY KEY AUTOINCREMENT,
    membership_number TEXT UNIQUE,
    first_name TEXT,
    last_name TEXT,
    email TEXT UNIQUE,
    phone TEXT,
    address TEXT,
    join_date DATE,
    membership_type TEXT,
    status TEXT
)
''')

cursor.execute('''
CREATE TABLE IF NOT EXISTS Transactions (
    transaction_id INTEGER PRIMARY KEY AUTOINCREMENT,
    member_id INTEGER,
    book_id INTEGER,
    issue_date DATE,
    due_date DATE,
    return_date DATE,
    fine_amount REAL,
    status TEXT,
    FOREIGN KEY(member_id) REFERENCES Members(member_id),
    FOREIGN KEY(book_id) REFERENCES Books(book_id)
)
''')

cursor.execute('''
CREATE TABLE IF NOT EXISTS Book_Reviews (
    review_id INTEGER PRIMARY KEY AUTOINCREMENT,
    book_id INTEGER,
    member_id INTEGER,
    rating INTEGER,
    review_text TEXT,
    review_date DATE,
    FOREIGN KEY(book_id) REFERENCES Books(book_id),
    FOREIGN KEY(member_id) REFERENCES Members(member_id)
)
''')

conn.commit()


def fetch_book_google(isbn):
    try:
        url = f'https://www.googleapis.com/books/v1/volumes?q=isbn:{isbn}'
        response = requests.get(url, timeout=8).json()
        if "items" in response:
            info = response['items'][0]['volumeInfo']
            return {
                'title': info.get('title', ''),
                'author': ', '.join(info.get('authors', [])),
                'publisher': info.get('publisher', ''),
                'publication_year': info.get('publishedDate', '')[:4],
                'description': info.get('description', ''),
                'page_count': info.get('pageCount', 0),
                'language': info.get('language', ''),
                'cover_image_url': info.get('imageLinks', {}).get('thumbnail', '')
            }
    except Exception as e:
        print("Google Books fetch error:", e)
    return None

def fetch_book_openlibrary(isbn):
    try:
        url = f'https://openlibrary.org/api/books?bibkeys=ISBN:{isbn}&format=json&jscmd=data'
        response = requests.get(url, timeout=8).json()
        key = f'ISBN:{isbn}'
        if key in response:
            info = response[key]
            return {
                'title': info.get('title', ''),
                'author': ', '.join([a.get('name','') for a in info.get('authors', [])]),
                'publisher': ', '.join([p.get('name','') for p in info.get('publishers', [])]) if info.get('publishers') else '',
                'publication_year': info.get('publish_date', '')[:4],
                'description': info.get('notes', '') if isinstance(info.get('notes',''), str) else '',
                'page_count': info.get('number_of_pages', 0),
                'language': info.get('languages', [{}])[0].get('key','').replace('/languages/',''),
                'cover_image_url': info.get('cover', {}).get('medium','')
            }
    except Exception as e:
        print("OpenLibrary fetch error:", e)
    return None

def fetch_book(isbn):
    data = fetch_book_google(isbn)
    if not data:
        data = fetch_book_openlibrary(isbn)
    return data


try:
    yag = yagmail.SMTP('your_email@gmail.com', 'your_app_password')  # replace
except Exception as e:
    print("Yagmail init error (notifications disabled):", e)
    yag = None

account_sid = 'YOUR_TWILIO_SID'
auth_token = 'YOUR_TWILIO_TOKEN'
try:
    twilio_client = Client(account_sid, auth_token)
except Exception as e:
    print("Twilio init error (SMS disabled):", e)
    twilio_client = None
twilio_from = '+1234567890'  # your Twilio number

def send_email(to_email, subject, body):
    if not yag:
        print("Email not sent - yagmail not configured.")
        return
    try:
        yag.send(to_email, subject, body)
    except Exception as e:
        print("Email failed:", e)

def send_sms(to_phone, body):
    if not twilio_client:
        print("SMS not sent - Twilio not configured.")
        return
    try:
        twilio_client.messages.create(
            body=body,
            from_=twilio_from,
            to=to_phone
        )
    except Exception as e:
        print("SMS failed:", e)



root = Tk()
root.title("Library Management System Full Version")
root.geometry("1200x800")

tabControl = ttk.Notebook(root)

dashboard_tab = Frame(tabControl)
tabControl.add(dashboard_tab, text='Dashboard')

books_tab = Frame(tabControl)
tabControl.add(books_tab, text='Book Management')

members_tab = Frame(tabControl)
tabControl.add(members_tab, text='Member Management')

transactions_tab = Frame(tabControl)
tabControl.add(transactions_tab, text='Transactions')

reviews_tab = Frame(tabControl)
tabControl.add(reviews_tab, text='Book Reviews')

tabControl.pack(expand=1, fill="both")

# Dashboard
stats_frame = Frame(dashboard_tab)
stats_frame.pack(pady=20)

books_count_label = Label(stats_frame, text="Total Books: 0", font=("Arial", 14))
books_count_label.grid(row=0, column=0, padx=20)
members_count_label = Label(stats_frame, text="Total Members: 0", font=("Arial", 14))
members_count_label.grid(row=0, column=1, padx=20)
borrowed_count_label = Label(stats_frame, text="Borrowed Books: 0", font=("Arial", 14))
borrowed_count_label.grid(row=0, column=2, padx=20)
overdue_count_label = Label(stats_frame, text="Overdue Books: 0", font=("Arial", 14))
overdue_count_label.grid(row=0, column=3, padx=20)

def update_dashboard():
    cursor.execute("SELECT COUNT(*) FROM Books")
    books_count = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM Members")
    members_count = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM Transactions WHERE status='issued'")
    borrowed_count = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM Transactions WHERE status='issued' AND due_date < date('now')")
    overdue_count = cursor.fetchone()[0]

    books_count_label.config(text=f"Total Books: {books_count}")
    members_count_label.config(text=f"Total Members: {members_count}")
    borrowed_count_label.config(text=f"Borrowed Books: {borrowed_count}")
    overdue_count_label.config(text=f"Overdue Books: {overdue_count}")

# Book management form
book_form = Frame(books_tab)
book_form.pack(pady=10)

Label(book_form, text="ISBN:").grid(row=0, column=0, padx=5, pady=5)
isbn_entry = Entry(book_form)
isbn_entry.grid(row=0, column=1, padx=5, pady=5)

Label(book_form, text="Title:").grid(row=1, column=0, padx=5, pady=5)
title_entry = Entry(book_form, width=50)
title_entry.grid(row=1, column=1, padx=5, pady=5)

Label(book_form, text="Author:").grid(row=2, column=0, padx=5, pady=5)
author_entry = Entry(book_form, width=50)
author_entry.grid(row=2, column=1, padx=5, pady=5)

Label(book_form, text="Publisher:").grid(row=3, column=0, padx=5, pady=5)
publisher_entry = Entry(book_form)
publisher_entry.grid(row=3, column=1, padx=5, pady=5)

Label(book_form, text="Year:").grid(row=4, column=0, padx=5, pady=5)
year_entry = Entry(book_form)
year_entry.grid(row=4, column=1, padx=5, pady=5)

Label(book_form, text="Category:").grid(row=5, column=0, padx=5, pady=5)
category_entry = Entry(book_form)
category_entry.grid(row=5, column=1, padx=5, pady=5)

Label(book_form, text="Total Copies:").grid(row=6, column=0, padx=5, pady=5)
total_copies_entry = Entry(book_form)
total_copies_entry.grid(row=6, column=1, padx=5, pady=5)

cover_label = Label(book_form, text="Cover Preview")
cover_label.grid(row=0, column=2, rowspan=7, padx=10)

def lookup_isbn():
    isbn = isbn_entry.get().strip()
    if not isbn:
        messagebox.showerror("Error", "Enter ISBN")
        return
    data = fetch_book(isbn)
    if data:
        title_entry.delete(0, END)
        title_entry.insert(0, data.get('title',''))
        author_entry.delete(0, END)
        author_entry.insert(0, data.get('author',''))
        publisher_entry.delete(0, END)
        publisher_entry.insert(0, data.get('publisher',''))
        year_entry.delete(0, END)
        year_entry.insert(0, data.get('publication_year',''))
        try:
            img_url = data.get('cover_image_url','')
            if img_url:
                response = requests.get(img_url, timeout=8)
                img = Image.open(BytesIO(response.content))
                img = img.resize((120,180))
                img = ImageTk.PhotoImage(img)
                cover_label.config(image=img)
                cover_label.image = img
        except Exception as e:
            print("Cover load error:", e)
    else:
        messagebox.showinfo("Info", "Book not found in APIs")

def add_book():
    isbn = isbn_entry.get().strip()
    title = title_entry.get().strip()
    author = author_entry.get().strip()
    publisher = publisher_entry.get().strip()
    year = year_entry.get().strip()
    category = category_entry.get().strip()
    total_copies_raw = total_copies_entry.get().strip()

    if not (isbn and title):
        messagebox.showerror("Error", "ISBN and Title required")
        return
    try:
        total_copies = int(total_copies_raw)
        if total_copies < 1:
            raise ValueError("total copies must be >= 1")
    except Exception:
        messagebox.showerror("Error", "Total copies must be a positive integer")
        return

    try:
        cursor.execute('''
        INSERT INTO Books (isbn, title, author, publisher, publication_year, category, total_copies, available_copies)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''', (isbn, title, author, publisher, year if year else None, category, total_copies, total_copies))
        conn.commit()
        messagebox.showinfo("Success", "Book added")
        update_dashboard()
    except sqlite3.IntegrityError as e:
        messagebox.showerror("Error", f"DB Integrity error: {e}")
    except Exception as e:
        messagebox.showerror("Error", f"Failed to add book: {e}")

Button(book_form, text="Lookup ISBN", command=lookup_isbn).grid(row=7, column=0, pady=10)
Button(book_form, text="Add Book", command=add_book).grid(row=7, column=1, pady=10)

# Members
Label(members_tab, text="First Name:").grid(row=0, column=0, padx=5, pady=5)
first_name_entry = Entry(members_tab)
first_name_entry.grid(row=0, column=1, padx=5, pady=5)

Label(members_tab, text="Last Name:").grid(row=1, column=0, padx=5, pady=5)
last_name_entry = Entry(members_tab)
last_name_entry.grid(row=1, column=1, padx=5, pady=5)

Label(members_tab, text="Email:").grid(row=2, column=0, padx=5, pady=5)
email_entry = Entry(members_tab)
email_entry.grid(row=2, column=1, padx=5, pady=5)

Label(members_tab, text="Phone:").grid(row=3, column=0, padx=5, pady=5)
phone_entry = Entry(members_tab)
phone_entry.grid(row=3, column=1, padx=5, pady=5)

def add_member():
    first = first_name_entry.get().strip()
    last = last_name_entry.get().strip()
    email = email_entry.get().strip()
    phone = phone_entry.get().strip()

    # Check for empty fields
    if not (first and last and email and phone):
        messagebox.showerror("Error", "All fields are required")
        return

    # Validate phone (digits only)
    if not re.fullmatch(r'\d{10,15}', phone):
        messagebox.showerror("Error", "Phone number must contain only digits (10–15 digits)")
        return

    # Validate email
    if not re.fullmatch(r"[^@]+@[^@]+\.[^@]+", email):
        messagebox.showerror("Error", "Please enter a valid email address")
        return

    membership_number = f"M{int(datetime.now().timestamp())}"
    join_date = datetime.now().date()

    try:
        cursor.execute('''
        INSERT INTO Members (membership_number, first_name, last_name, email, phone, join_date, status)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (membership_number, first, last, email, phone, str(join_date), 'active'))
        conn.commit()
        messagebox.showinfo("Success", "Member added successfully!")
        update_dashboard()
    except sqlite3.IntegrityError:
        messagebox.showerror("Error", "Email already exists")
    except Exception as e:
        messagebox.showerror("Error", f"Failed to add member: {e}")

Button(members_tab, text="Add Member", command=add_member).grid(row=4, column=0, columnspan=2, pady=10)


Label(transactions_tab, text="Member ID:").grid(row=0, column=0, padx=5, pady=5)
tran_member_entry = Entry(transactions_tab)
tran_member_entry.grid(row=0, column=1, padx=5, pady=5)

Label(transactions_tab, text="Book ID:").grid(row=1, column=0, padx=5, pady=5)
tran_book_entry = Entry(transactions_tab)
tran_book_entry.grid(row=1, column=1, padx=5, pady=5)

def issue_book():
    member_id = tran_member_entry.get().strip()
    book_id = tran_book_entry.get().strip()
    if not (member_id and book_id):
        messagebox.showerror("Error", "Both IDs required")
        return
    try:
        cursor.execute("SELECT available_copies FROM Books WHERE book_id=?", (book_id,))
        row = cursor.fetchone()
        if row and row[0] > 0:
            issue_date = datetime.now().date()
            due_date = issue_date + timedelta(days=14)
            cursor.execute('''
            INSERT INTO Transactions (member_id, book_id, issue_date, due_date, status)
            VALUES (?, ?, ?, ?, ?)
            ''', (member_id, book_id, str(issue_date), str(due_date), 'issued'))
            cursor.execute("UPDATE Books SET available_copies = available_copies - 1 WHERE book_id=?", (book_id,))
            conn.commit()
            cursor.execute("SELECT email, phone FROM Members WHERE member_id=?", (member_id,))
            member = cursor.fetchone()
            if member:
                email, phone = member
                send_email(email, "Book Issued", f"Book ID {book_id} issued. Due date: {due_date}")
                send_sms(phone, f"Book ID {book_id} issued. Due: {due_date}")
            messagebox.showinfo("Success", f"Book issued, due date: {due_date}")
            update_dashboard()
        else:
            messagebox.showerror("Error", "Book not available")
    except Exception as e:
        messagebox.showerror("Error", f"Failed to issue book: {e}")

def return_book():
    member_id = tran_member_entry.get().strip()
    book_id = tran_book_entry.get().strip()
    try:
        cursor.execute('''
        SELECT transaction_id, due_date FROM Transactions 
        WHERE member_id=? AND book_id=? AND status='issued'
        ''', (member_id, book_id))
        row = cursor.fetchone()
        if row:
            transaction_id, due_date = row
            return_date = datetime.now().date()
            due_dt = datetime.strptime(due_date, "%Y-%m-%d").date()
            late_days = max((return_date - due_dt).days, 0)
            fine = late_days * 5
            cursor.execute('''
            UPDATE Transactions SET return_date=?, fine_amount=?, status='returned'
            WHERE transaction_id=?
            ''', (str(return_date), fine, transaction_id))
            cursor.execute("UPDATE Books SET available_copies = available_copies + 1 WHERE book_id=?", (book_id,))
            conn.commit()
            messagebox.showinfo("Returned", f"Book returned. Fine: R{fine}")
            update_dashboard()
        else:
            messagebox.showerror("Error", "No issued transaction found")
    except Exception as e:
        messagebox.showerror("Error", f"Failed to return book: {e}")

Button(transactions_tab, text="Issue Book", command=issue_book).grid(row=2, column=0, pady=10)
Button(transactions_tab, text="Return Book", command=return_book).grid(row=2, column=1, pady=10)

update_dashboard()
root.mainloop()
