from django.shortcuts import render


def csrf_failure(
     request,
     reason="",
     template_name="errors/csrf_failure.html",
     status_code=403,
     **kwargs,  # on the off chance of extra variables being passed in
 ):
    return render(
        request,
        template_name,
        {"reason": reason},
        status=status_code,
    )
