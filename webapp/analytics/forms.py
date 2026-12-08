from datetime import date

from django import forms
from django.conf import settings
from django.contrib.auth import get_user_model, password_validation

from .models import Dataset, Report, ScheduledReport
from .roles import ROLES

ALLOWED_EXT = (".csv", ".xlsx", ".xlsm", ".txt")


class UploadForm(forms.Form):
    name = forms.CharField(max_length=120, help_text="A label for this dataset, e.g. the company or store name.")
    file = forms.FileField(help_text="CSV or Excel (.xlsx), up to 50 MB. Needs an order-date and a sales column.")
    description = forms.CharField(max_length=300, required=False)
    date_column = forms.CharField(max_length=120, required=False, label="Order-date column (optional)",
                                  help_text="Only if auto-detection fails: the exact header of the date column.")
    sales_column = forms.CharField(max_length=120, required=False, label="Sales column (optional)")

    def clean_file(self):
        f = self.cleaned_data["file"]
        if not f.name.lower().endswith(ALLOWED_EXT):
            raise forms.ValidationError("Upload a .csv or .xlsx file.")
        if f.size == 0:
            raise forms.ValidationError("The file is empty.")
        if f.size > settings.CIQ_MAX_UPLOAD_MB * 1024 * 1024:
            raise forms.ValidationError(f"The file is larger than {settings.CIQ_MAX_UPLOAD_MB} MB.")
        return f

    def clean_name(self):
        n = self.cleaned_data["name"].strip()
        if Dataset.objects.filter(name__iexact=n).exists():
            raise forms.ValidationError("A dataset with this name already exists.")
        return n


class ReportForm(forms.Form):
    dataset = forms.ModelChoiceField(queryset=Dataset.objects.filter(status=Dataset.Status.READY), empty_label=None)
    period = forms.ChoiceField(choices=Report.Period.choices, initial="monthly")
    reference_date = forms.DateField(required=False, widget=forms.DateInput(attrs={"type": "date"}),
                                     help_text="Any day inside the day / week / month / quarter to report on.")
    start = forms.DateField(required=False, widget=forms.DateInput(attrs={"type": "date"}))
    end = forms.DateField(required=False, widget=forms.DateInput(attrs={"type": "date"}))
    category = forms.CharField(required=False)
    region = forms.CharField(required=False)
    title = forms.CharField(max_length=200, required=False)
    use_ai = forms.BooleanField(required=False, initial=True, label="Write insights with AI (Claude)")

    def clean(self):
        c = super().clean()
        ds, period = c.get("dataset"), c.get("period")
        if not ds:
            return c
        if period == "custom":
            s, e = c.get("start"), c.get("end")
            if not s or not e:
                raise forms.ValidationError("Choose a start and an end date for a custom report.")
            if s > e:
                raise forms.ValidationError("The start date must be on or before the end date.")
            if (e - s).days > 3660:
                raise forms.ValidationError("A custom range can be at most 10 years.")
        else:
            ref = c.get("reference_date") or ds.date_max
            c["reference_date"] = ref
            s = e = ref
        if ds.date_min and ds.date_max and (e < ds.date_min or s > ds.date_max):
            raise forms.ValidationError(
                f"The dataset has orders from {ds.date_min:%d %b %Y} to {ds.date_max:%d %b %Y}; the chosen dates are outside it.")
        return c


class ScheduleForm(forms.ModelForm):
    class Meta:
        model = ScheduledReport
        fields = ["name", "dataset", "frequency", "anchor", "recipients", "use_ai"]
        widgets = {"recipients": forms.TextInput(attrs={"placeholder": "sales@company.com, ceo@company.com"})}
        labels = {"anchor": "Reporting window", "use_ai": "Write insights with AI (Claude)"}

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.fields["dataset"].queryset = Dataset.objects.filter(status=Dataset.Status.READY)

    def clean_recipients(self):
        raw = self.cleaned_data.get("recipients", "")
        emails = [e.strip() for e in raw.replace(";", ",").split(",") if e.strip()]
        v = forms.EmailField()
        bad = []
        for e in emails:
            try:
                v.clean(e)
            except forms.ValidationError:
                bad.append(e)
        if bad:
            raise forms.ValidationError(f"Not valid email addresses: {', '.join(bad)}")
        if len(emails) > 20:
            raise forms.ValidationError("At most 20 recipients.")
        return ", ".join(emails)


class UserCreateForm(forms.Form):
    username = forms.RegexField(regex=r"^[\w.@+-]{3,150}$", max_length=150,
                                error_messages={"invalid": "3+ characters: letters, digits and @ . + - _ only."})
    email = forms.EmailField()
    role = forms.ChoiceField(choices=[(r, r) for r in ROLES], initial="Viewer")
    password = forms.CharField(widget=forms.PasswordInput, min_length=8)

    def clean_username(self):
        u = self.cleaned_data["username"]
        if get_user_model().objects.filter(username__iexact=u).exists():
            raise forms.ValidationError("This username is taken.")
        return u

    def clean(self):
        c = super().clean()
        if c.get("password"):
            user = get_user_model()(username=c.get("username", ""), email=c.get("email", ""))
            password_validation.validate_password(c["password"], user)
        return c


def parse_iso(v, default=None):
    try:
        return date.fromisoformat(v) if v else default
    except ValueError:
        return default
