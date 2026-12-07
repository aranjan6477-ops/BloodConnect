"""Simplified red blood cell donor-to-recipient compatibility reference."""
DONOR_TO_RECIPIENTS = {
    "O-": ["O-", "O+", "A-", "A+", "B-", "B+", "AB-", "AB+"],
    "O+": ["O+", "A+", "B+", "AB+"],
    "A-": ["A-", "A+", "AB-", "AB+"],
    "A+": ["A+", "AB+"],
    "B-": ["B-", "B+", "AB-", "AB+"],
    "B+": ["B+", "AB+"],
    "AB-": ["AB-", "AB+"],
    "AB+": ["AB+"],
}
DISCLAIMER = (
    "This is a simplified red blood cell compatibility reference only. "
    "Actual transfusion decisions must be made by qualified medical professionals "
    "after proper blood-bank testing and cross-matching."
)


def get_compatible_donor_groups(recipient_group):
    return [donor for donor, recipients in DONOR_TO_RECIPIENTS.items() if recipient_group in recipients]
