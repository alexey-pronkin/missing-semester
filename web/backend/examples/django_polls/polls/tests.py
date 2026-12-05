import datetime
from django.db import connection
from django.db.models import F
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from .models import Choice, Question


def create_question(text: str, days: int) -> Question:
    """Вопрос с датой публикации `days` дней от текущего момента (минус — в прошлом)."""
    return Question.objects.create(
        question_text=text, pub_date=timezone.now() + datetime.timedelta(days=days)
    )


class QuestionModelTests(TestCase):
    def test_was_published_recently_with_future_question(self):
        future = Question(pub_date=timezone.now() + datetime.timedelta(days=30))
        self.assertIs(future.was_published_recently(), False)

    def test_was_published_recently_with_old_question(self):
        old = Question(pub_date=timezone.now() - datetime.timedelta(days=1, seconds=1))
        self.assertIs(old.was_published_recently(), False)

    def test_was_published_recently_with_recent_question(self):
        recent = Question(pub_date=timezone.now() - datetime.timedelta(hours=23, minutes=59))
        self.assertIs(recent.was_published_recently(), True)


class IndexViewTests(TestCase):
    def test_no_questions(self):
        response = self.client.get(reverse("polls:index"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "No polls are available.")
        self.assertQuerySetEqual(response.context["latest_question_list"], [])

    def test_past_question_is_shown(self):
        question = create_question("Past question.", days=-30)
        response = self.client.get(reverse("polls:index"))
        self.assertQuerySetEqual(response.context["latest_question_list"], [question])

    def test_future_question_is_hidden(self):
        create_question("Future question.", days=30)
        response = self.client.get(reverse("polls:index"))
        self.assertContains(response, "No polls are available.")
        self.assertQuerySetEqual(response.context["latest_question_list"], [])

    def test_only_five_latest_in_desc_order(self):
        questions = [create_question(f"Q{i}", days=-i) for i in range(1, 8)]
        response = self.client.get(reverse("polls:index"))
        self.assertQuerySetEqual(response.context["latest_question_list"], questions[:5])


class DetailViewTests(TestCase):
    def test_unknown_question_returns_404(self):
        response = self.client.get(reverse("polls:detail", args=(999,)))
        self.assertEqual(response.status_code, 404)

    def test_future_question_returns_404(self):
        future = create_question("Future question.", days=5)
        response = self.client.get(reverse("polls:detail", args=(future.id,)))
        self.assertEqual(response.status_code, 404)

    def test_past_question_is_displayed(self):
        past = create_question("Past Question.", days=-5)
        response = self.client.get(reverse("polls:detail", args=(past.id,)))
        self.assertContains(response, past.question_text)


class VoteViewTests(TestCase):
    def setUp(self):
        self.question = create_question("Best language?", days=-1)
        self.choice = Choice.objects.create(question=self.question, choice_text="Python")

    def test_vote_increments_and_redirects_to_results(self):
        url = reverse("polls:vote", args=(self.question.id,))
        response = self.client.post(url, {"choice": self.choice.id})
        self.assertRedirects(response, reverse("polls:results", args=(self.question.id,)))
        self.choice.refresh_from_db()
        self.assertEqual(self.choice.votes, 1)

    def test_vote_is_single_update_with_f_expression(self):
        url = reverse("polls:vote", args=(self.question.id,))
        with CaptureQueriesContext(connection) as ctx:
            self.client.post(url, {"choice": self.choice.id})
        updates = [q["sql"] for q in ctx.captured_queries if q["sql"].startswith("UPDATE")]
        self.assertEqual(len(updates), 1)
        # Инкремент считает база, а не Python: в SQL нет литерала нового значения.
        self.assertIn('"votes" = ("polls_choice"."votes" + 1)', updates[0])

    def test_lost_update_without_f_vs_atomic_f(self):
        # Два «запроса» прочитали одну и ту же строку до записи.
        a = Choice.objects.get(pk=self.choice.pk)
        b = Choice.objects.get(pk=self.choice.pk)
        a.votes += 1
        a.save()
        b.votes += 1
        b.save()  # перезаписывает votes=1 поверх votes=1: один голос потерян
        self.choice.refresh_from_db()
        self.assertEqual(self.choice.votes, 1)

        # Те же два инкремента через F(): каждый UPDATE читает актуальное значение в базе.
        for _ in range(2):
            Choice.objects.filter(pk=self.choice.pk).update(votes=F("votes") + 1)
        self.choice.refresh_from_db()
        self.assertEqual(self.choice.votes, 3)

    def test_vote_without_choice_rerenders_form_with_error(self):
        url = reverse("polls:vote", args=(self.question.id,))
        response = self.client.post(url, {})
        self.assertContains(response, "You didn&#x27;t select a choice.", status_code=400)
        self.choice.refresh_from_db()
        self.assertEqual(self.choice.votes, 0)

    def test_vote_for_unknown_question_returns_404(self):
        response = self.client.post(reverse("polls:vote", args=(999,)), {"choice": 1})
        self.assertEqual(response.status_code, 404)

    def test_vote_for_future_question_returns_404(self):
        future = create_question("Future", days=3)
        choice = Choice.objects.create(question=future, choice_text="x")
        response = self.client.post(reverse("polls:vote", args=(future.id,)), {"choice": choice.id})
        self.assertEqual(response.status_code, 404)

    def test_vote_requires_post(self):
        response = self.client.get(reverse("polls:vote", args=(self.question.id,)))
        self.assertEqual(response.status_code, 405)

    def test_choice_of_another_question_is_rejected(self):
        other = create_question("Other", days=-1)
        foreign = Choice.objects.create(question=other, choice_text="foreign")
        url = reverse("polls:vote", args=(self.question.id,))
        response = self.client.post(url, {"choice": foreign.id})
        self.assertEqual(response.status_code, 400)


class AdminTests(TestCase):
    def test_question_admin_changelist_opens(self):
        from django.contrib.auth.models import User

        admin_user = User.objects.create_superuser("admin", "a@example.com", "pass")
        self.client.force_login(admin_user)
        create_question("In admin", days=-1)
        response = self.client.get(reverse("admin:polls_question_changelist"))
        self.assertContains(response, "In admin")
