import os
import boto3
import sqlite3
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from openai import OpenAI 
from image_utils import extract_inventory_number_from_image
from rekognize import aws_rekognition_extract_inventory_info
from dotenv import load_dotenv


load_dotenv()


class RestaurantInventory:
    """
    A class to manage restaurant inventory using an SQLite database.

    The RestaurantInventory class provides methods to add, update, remove, and delete items in the inventory.
    It also allows generating reports of the current inventory and sending these reports via email.

    Attributes:
    conn (sqlite3.Connection): The connection object to the SQLite database.
    cursor (sqlite3.Cursor): The cursor object to execute SQL commands.

    Methods:
    create_table(): Creates the inventory table in the database if it doesn't exist.
    add_item(inventory_number, description, quantity, location): Adds a new item to the inventory.
    update_quantity(inventory_number, quantity): Updates the quantity of an existing item.
    remove_item(inventory_number): Removes an item from the inventory.
    delete_inventory(): Deletes all items from the inventory.
    generate_report(): Retrieves all items from the inventory and returns them as a list of tuples.
    send_report_via_email(rows, recipient_email): Sends an inventory report via email.
    __del__(): Closes the database connection when the object is deleted.
    """
    def __init__(self):
        """
        Initialize the RestaurantInventory class.

        Connects to an SQLite database named 'inventory.db' and creates an inventory table if it doesn't exist.

        Parameters:
        None

        Returns:
        None
        """
        self.create_table()
        self.aws_client = boto3.client('rekognition')
        self.openai_client = OpenAI(api_key=os.environ["OPENAI_API_KEY"])

    def create_connection(self):
        """
        Establishes a connection to the SQLite database 'inventory.db'.

        This method creates a connection object to the SQLite database and a cursor object to execute SQL commands.
        The connection and cursor objects are stored as attributes of the RestaurantInventory class.

        Parameters:
        None

        Returns:
        None

        The method does not return any value, but it sets up the connection and cursor attributes of the RestaurantInventory class.
        """
        self.conn = sqlite3.connect('/storage/inventory.db')
        self.cursor = self.conn.cursor()

    def create_table(self):
        """
        Create an inventory table in the SQLite database if it doesn't exist.

        This function connects to the SQLite database and creates a table named 'inventory' with the following columns:
        - inventory_number: a text field to store the unique inventory number (primary key)
        - description: a text field to store the item description
        - quantity: an integer field to store the item quantity
        - location: a text field to store the item location

        Parameters:
        None

        Returns:
        None
        """
        self.create_connection()
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS inventory (
                inventory_number TEXT PRIMARY KEY,
                description TEXT,
                quantity INTEGER,
                location TEXT
            )
        ''')
        self.conn.commit()
        self.conn.close()


    def add_item(self, inventory_number, description, quantity, location):
        """
        Add a new item to the inventory table.

        This function inserts a new item into the inventory table with the provided inventory number, description, quantity, and location.
        If an item with the same inventory number already exists in the table, no changes are made.

        Parameters:
        inventory_number (str): The unique inventory number of the item.
        description (str): The description of the item.
        quantity (int): The quantity of the item.
        location (str): The location of the item.

        Returns:
        None
        """
        self.create_connection()
        try:
            # Insert a new item into the inventory table
            self.cursor.execute('''
                INSERT INTO inventory (inventory_number, description, quantity, location)
                VALUES (?, ?, ?, ?)
            ''', (inventory_number, description, quantity, location))
            self.conn.commit()
        except sqlite3.IntegrityError:
            # If an item with the same inventory number already exists, update instead
            self.cursor.execute('''
                UPDATE inventory
                SET quantity = ?
                WHERE inventory_number = ?
            ''', (quantity, inventory_number))
            self.conn.commit()
        finally:
            self.conn.close()

    def update_quantity(self, inventory_number, quantity):
        """
        Update the quantity of an existing item in the inventory table.

        This function updates the quantity of an item with the given inventory number in the SQLite database.
        If the item exists in the inventory, the quantity is updated with the provided value.
        If the update is successful, the changes are committed to the database.

        Parameters:
        inventory_number (str): The unique inventory number of the item to be updated.
        quantity (int): The new quantity value for the item.

        Returns:
        None
        """
        self.create_connection()
        self.cursor.execute('''
            UPDATE inventory
            SET quantity = ?
            WHERE inventory_number = ?
        ''', (quantity, inventory_number))
        if self.cursor.rowcount > 0:
            # Commit changes if the update was successful
            self.conn.commit()
            
        self.conn.close()

    def remove_item(self, inventory_number):
        """
        Remove an item from the inventory table based on the provided inventory number.

        Parameters:
        inventory_number (str): The unique inventory number of the item to be removed.

        Returns:
        None

        This function deletes an item from the inventory table using the provided inventory number.
        If the item exists in the inventory, it is removed from the table and the changes are committed to the database.
        If the removal is successful, no return value is provided.
        """
        self.create_connection()
        self.cursor.execute('''
            DELETE FROM inventory
            WHERE inventory_number = ?
        ''', (inventory_number,))
        if self.cursor.rowcount > 0:
            # Commit changes if the removal was successful
            self.conn.commit()

        self.conn.close()

    def delete_inventory(self):
        """
        Delete all items from the inventory table.

        This function connects to the SQLite database and deletes all items from the 'inventory' table.
        After the deletion, the changes are committed to the database.

        Parameters:
        None

        Returns:
        None
        """
        self.create_connection()
        self.cursor.execute('DELETE FROM inventory')
        self.conn.commit()
        self.conn.close()

    def generate_report(self):
        """
        Generate a report of all items in the inventory table.

        Retrieves all items from the 'inventory' table in the SQLite database and returns them as a list of tuples.
        Each tuple represents a row in the table, containing the inventory number, description, quantity, and location.

        Parameters:
        None

        Returns:
        rows (list of tuples): A list of tuples, where each tuple represents an item in the inventory table.
        Each tuple contains the following elements:
        - inventory_number (str): The unique inventory number of the item.
        - description (str): The description of the item.
        - quantity (int): The quantity of the item.
        - location (str): The location of the item.
        """
        self.create_connection()
        self.cursor.execute('SELECT * FROM inventory')
        rows = self.cursor.fetchall()
        self.conn.close()
        return rows

    def send_report_via_email(self, rows, recipient_email):
        """
        Sends an inventory report via email.

        This function sets up an SMTP connection to send an email containing an inventory report.
        The inventory report is generated from the provided rows of inventory data.

        Parameters:
        rows (list of tuples): A list of tuples, where each tuple represents an item in the inventory table.
        Each tuple contains the following elements:
        - inventory_number (str): The unique inventory number of the item.
        - description (str): The description of the item.
        - quantity (int): The quantity of the item.
        - location (str): The location of the item.

        recipient_email (str): The email address of the recipient to whom the inventory report will be sent.

        Returns:
        None

        This function sends an email containing an inventory report to the specified recipient_email.
        If the email is sent successfully, it prints "Inventory report email sent successfully."
        If an error occurs while sending the email, it prints "Failed to send email: {e}", where {e} is the exception message.
        """
        # Set up the SMTP server
        smtp_server = "smtp.gmail.com"
        smtp_port = 587
        sender_email = os.getenv('SENDER_EMAIL')
        sender_password = os.getenv('SENDER_PASSWORD')

        # Create the email content
        message = MIMEMultipart()
        message['From'] = sender_email
        message['To'] = recipient_email
        message['Subject'] = "Restaurant Inventory Report"

        # Create the HTML content for the inventory report
        html_content = "<h2>Current Inventory Report</h2><table border='1'><tr><th>Inventory Number</th><th>Description</th><th>Quantity</th><th>Location</th></tr>"
        for row in rows:
            html_content += f"<tr><td>{row[0]}</td><td>{row[1]}</td><td>{row[2]}</td><td>{row[3]}</td></tr>"
        html_content += "</table>"

        # Attach the HTML content to the email
        message.attach(MIMEText(html_content, 'html'))

        # Send the email
        try:
            server = smtplib.SMTP(smtp_server, smtp_port)
            server.starttls()
            server.login(sender_email, sender_password)
            server.send_message(message)
            server.quit()
            print("Inventory report email sent successfully.")
        except Exception as e:
            print(f"Failed to send email: {e}")


    def __del__(self):
        """
        Close the database connection when the RestaurantInventory object is deleted.

        This method is called when the RestaurantInventory object is garbage collected.
        It ensures that the SQLite database connection is properly closed, freeing up system resources.

        Parameters:
        None

        Returns:
        None
        """
        try:
            self.conn.close()
        except Exception as e:
            pass


    def openai_extract_image(self, image_bytes):
        inventory_info = extract_inventory_number_from_image(image_bytes, self.openai_client)
        
        return inventory_info


    def aws_extract_image(self, image_bytes):
        inventory_info = aws_rekognition_extract_inventory_info(image_bytes, self.aws_client, self.openai_client)
        
        return inventory_info
