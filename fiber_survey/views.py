from django.shortcuts import render, redirect, get_object_or_404
from .forms import FiberSurveyForm
from .models import FiberSurvey
from django.http import HttpResponse
from django.template.loader import render_to_string
from weasyprint import HTML


def survey_create(request):
    form = FiberSurveyForm(request.POST or None)

    if form.is_valid():
        survey = form.save()
        return redirect("survey_pdf", pk=survey.pk)

    return render(request, "survey/form.html", {"form": form})


def survey_pdf(request, pk):
    survey = get_object_or_404(FiberSurvey, pk=pk)

    html_string = render_to_string("survey/pdf.html", {
        "survey": survey
    })

    pdf = HTML(string=html_string).write_pdf()

    response = HttpResponse(pdf, content_type='application/pdf')
    response['Content-Disposition'] = 'filename="fiber_survey.pdf"'
    return response
