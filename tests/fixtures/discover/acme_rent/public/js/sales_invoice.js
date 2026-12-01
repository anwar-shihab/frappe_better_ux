frappe.ui.form.on("Sales Invoice", {
  refresh(frm) {
    frm.add_custom_button(__("Link to lease"), () => {});
    frm.add_custom_button(__("Rebuild rent lines"), () => {});
    frm.set_intro("Rent invoice", "blue");
  },
});
