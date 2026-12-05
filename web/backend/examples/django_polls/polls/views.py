from django.db.models import F
from django.http import HttpRequest, HttpResponse, HttpResponseRedirect
from django.shortcuts import get_object_or_404, render
from django.urls import reverse
from django.utils import timezone
from django.views import generic
from django.views.decorators.http import require_POST

from .models import Choice, Question


def published_questions():
    """Вопросы, у которых дата публикации уже наступила."""
    return Question.objects.filter(pub_date__lte=timezone.now())


class IndexView(generic.ListView):
    template_name = "polls/index.html"
    context_object_name = "latest_question_list"

    def get_queryset(self):
        return published_questions().order_by("-pub_date")[:5]


class DetailView(generic.DetailView):
    model = Question
    template_name = "polls/detail.html"

    def get_queryset(self):
        # Вопрос из будущего по прямой ссылке отдаёт 404, а не страницу.
        return published_questions()


class ResultsView(generic.DetailView):
    model = Question
    template_name = "polls/results.html"

    def get_queryset(self):
        return published_questions()


@require_POST
def vote(request: HttpRequest, question_id: int) -> HttpResponse:
    question = get_object_or_404(published_questions(), pk=question_id)
    try:
        selected_choice = question.choices.get(pk=request.POST["choice"])
    except (KeyError, ValueError, Choice.DoesNotExist):
        return render(
            request,
            "polls/detail.html",
            {"question": question, "error_message": "You didn't select a choice."},
            status=400,
        )
    # F() превращается в `UPDATE ... SET votes = votes + 1`: инкремент делает база,
    # поэтому два одновременных голоса не перетрут друг друга (нет read-modify-write в Python).
    Choice.objects.filter(pk=selected_choice.pk).update(votes=F("votes") + 1)
    # Post/Redirect/Get: обновление страницы не отправит голос повторно.
    return HttpResponseRedirect(reverse("polls:results", args=(question.id,)))
