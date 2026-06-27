import os
import base64
import dash
from dash import dcc, html, Input, Output, State
import dash_ag_grid
from image_utils import extract_inventory_number_from_image, heic_to_png
from inventory import RestaurantInventory


# Create Dash app
app = dash.Dash(__name__)
inventory = RestaurantInventory()
server = app.server


# Define layout of the web application
app.layout = html.Div([
    html.H1("Restaurant Inventory Management"),

    # Section for adding a new item
    html.Div([
        html.H3("Add New Item"),
        dcc.Loading(
            children=[
                dcc.Upload(
                    id="image-upload",
                    children=html.Div([
                        'Drag and Drop or ',
                        html.A('Select an Image File')
                    ]),
                    style={
                        'width': '200px', 'height': '60px', 'lineHeight': '60px',
                        'borderWidth': '1px', 'borderStyle': 'dashed', 'borderRadius': '5px',
                        'textAlign': 'center', 'margin': '10px'
                    },
                    multiple=False
                ),
                html.Img(id='image-preview', style={'width': '200px', 'height': '200px'}),
            ],
            type="circle"
        ),
        dcc.Loading(
            children=[
                html.Button("Extract Inventory Number", id="extract-button", n_clicks=0),
                html.Div(id="extracted-inventory-number"),
                dcc.Input(id="manual-inventory-number", type="text", placeholder="Enter inventory number manually (optional)..."),
                dcc.Input(id="description", type="text", placeholder="Enter item description..."),
                dcc.Input(id="quantity", type="number", placeholder="Enter item quantity..."),
                dcc.Input(id="location", type="text", placeholder="Enter item location..."),
                html.Button("Add Item", id="add-item-button", n_clicks=0)
            ]
        )
    ]),

    html.Hr(),

    # Section for updating item quantity
    html.Div([
        html.H3("Update Item Quantity"),
        dcc.Input(id="update-inventory-number", type="text", placeholder="Enter inventory number..."),
        dcc.Input(id="update-quantity", type="number", placeholder="Enter new quantity..."),
        html.Button("Update Quantity", id="update-quantity-button", n_clicks=0)
    ]),

    html.Hr(),

    # Section for removing an item
    html.Div([
        html.H3("Remove Item"),
        dcc.Input(id="remove-inventory-number", type="text", placeholder="Enter inventory number..."),
        html.Button("Remove Item", id="remove-item-button", n_clicks=0)
    ]),

    html.Hr(),

    # Section for deleting the entire inventory
    html.Div([
        html.H3("Delete Entire Inventory"),
        html.Button("Delete Inventory", id="delete-inventory-button", n_clicks=0)
    ]),

    html.Hr(),

    # Section to display the current inventory
    html.Div([
        html.H3("Current Inventory"),
        dash_ag_grid.AgGrid(
            id="inventory-table",
            columnDefs=[
                {"headerName": "Inventory Number", "field": "inventory_number", "editable": True},
                {"headerName": "Description", "field": "description", "editable": True},
                {"headerName": "Quantity", "field": "quantity", "editable": True},
                {"headerName": "Location", "field": "location", "editable": True}
            ],
            rowData=[],
            style={"height": "300px", "width": "100%"}
        ),
        html.Button("Save Changes to Database", id="save-table-button", n_clicks=0),
        html.Button("Send Inventory Report via Email", id="send-email-button", n_clicks=0),
        dcc.Input(id="recipient-email", type="email", placeholder="Enter recipient email address...", style={"margin-top": "10px"})
    ])
])


@app.callback(
    Output('image-preview', 'src'),
    Input("image-upload", "contents"),
    State("image-upload", "filename")
)
def show_image_preview(contents, filename):
    if contents is not None:
        # Decode the uploaded image
        content_type, content_string = contents.split(',')
        encoded_image = heic_to_png(content_string)
        return "data:image/{};base64,{}".format(content_type, encoded_image)


@app.callback(
    Output("manual-inventory-number", "value"),
    Output("description", "value"),
    Input("extract-button", "n_clicks"),
    State('image-preview', 'src')
)
def extract_inventory_number(n_clicks, contents):
    if n_clicks > 0 and contents is not None:
        # Decode the uploaded image
        content_type, content_string = contents.split(',')

        # Extract inventory information using GPT-4
        # inventory_info = inventory.openai_extract_image(content_string)
        inventory_info = inventory.aws_extract_image(content_string)
        return inventory_info.get("inventory_number", ""), inventory_info.get("description", "").title()
    return "", ""


# Callback to save the current table to the database
@app.callback(
    Output("save-table-button", "n_clicks"),
    Input("save-table-button", "n_clicks"),
    State("inventory-table", "rowData")
)
def save_table_to_database(n_clicks, table_data):
    if n_clicks > 0 and table_data:
        for row in table_data:
            inventory.update_quantity(row['inventory_number'], row['quantity'])
    return 0


# Callback to manage inventory actions and update the inventory table
@app.callback(
    [
        Output("inventory-table", "rowData"),
        Output("quantity", "value"),
        Output("location", "value"),
        Output("update-inventory-number", "value"),
        Output("update-quantity", "value"),
        Output("remove-inventory-number", "value")
    ],
    [
        Input("add-item-button", "n_clicks"),
        Input("update-quantity-button", "n_clicks"),
        Input("remove-item-button", "n_clicks"),
        Input("delete-inventory-button", "n_clicks")
    ],
    [
        State("manual-inventory-number", "value"),
        State("description", "value"),
        State("quantity", "value"),
        State("location", "value"),
        State("update-inventory-number", "value"),
        State("update-quantity", "value"),
        State("remove-inventory-number", "value")
    ]
)
def manage_inventory(add_n, update_n, remove_n, delete_n, manual_inventory_number, description, quantity, location, update_number, update_quantity, remove_number):
    # Add a new item to the inventory if the Add button is clicked
    if add_n > 0:
        inventory_number = manual_inventory_number
        if inventory_number:
            inventory.add_item(inventory_number, description, quantity, location)

    # Update the quantity of an existing item if the Update button is clicked
    if update_n > 0 and update_number:
        inventory.update_quantity(update_number, update_quantity)

    # Remove an item from the inventory if the Remove button is clicked
    if remove_n > 0 and remove_number:
        inventory.remove_item(remove_number)

    # Delete the entire inventory if the Delete button is clicked
    if delete_n > 0:
        inventory.delete_inventory()

    # Generate and return the current inventory data
    rows = inventory.generate_report()
    return [{"inventory_number": row[0], "description": row[1], "quantity": row[2], "location": row[3]} for row in rows], "", "", "", "", ""


# Callback to send inventory report via email
@app.callback(
    Output("send-email-button", "n_clicks"),
    Input("send-email-button", "n_clicks"),
    State("recipient-email", "value")
)
def send_email_report(n_clicks, recipient_email):
    if n_clicks > 0 and recipient_email:
        rows = inventory.generate_report()
        inventory.send_report_via_email(rows, recipient_email)
    return 0


if __name__ == "__main__":
    # Run the Dash app
    app.run_server(debug=False, port=8050, host="0.0.0.0")
