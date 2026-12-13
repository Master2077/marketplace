from django.views.generic import FormView

from .forms import ContactForm


class ContactView(FormView):
    """Показывает форму связи и сохраняет корректно заполненное обращение."""
    template_name = "contacts/contacts.html"
    form_class = ContactForm

    def get_context_data(self, **kwargs):
        """Добавляет признак успешной отправки для сообщения на странице."""
        context = super().get_context_data(**kwargs)
        context.setdefault("success", False)
        return context

    def form_valid(self, form):
        """Сохраняет обращение и показывает пустую форму с подтверждением отправки."""
        form.save()
        return self.render_to_response(self.get_context_data(form=self.form_class(), success=True))
