# Holdout cases. Keep these separate and run after the first implementation.
CASES = [
 ("Need a dental website with appointment booking, booking confirmation is automatic.", "+dental website,+appointment booking", "block"),
 ("Create a museum website with site search; deliver by 9-20-2027.", "+museum website,+site search,+9-20-2027", "pass"),
 ("Create an employee management app, allowing users to upload files. We need it tomorrow.", "+employee management app,+upload files", "block"),
 ("Make a travel website. Exclude registration and payments. Add a contact form.", "+travel website,-registration,-payments,+contact form", "pass"),
 ("Build a data dashboard with reports. We also need a school website.", "+data dashboard,+school website,+reports", "review"),
 ("Make a healthcare website with a contact form; potential expiry dates are on 02/01/2027.", "+healthcare website,+contact form", "pass"),
 ("Develop a library management system with user accounts and role-based access. Delivery by the end of this month.", "+library management system,+user accounts,+role-based access", "block"),
 ("Build a student management app. Users can edit profiles, and email notifications are optional.", "+student management app,+edit profiles", "pass"),
 ("Build an event website with registration. Complete this within a month.", "+event website,+registration,+within a month", "pass"),
 ("Build a retail site with product search and invoice generation.", "+retail site,+product search,+invoice generation", "pass"),
]
