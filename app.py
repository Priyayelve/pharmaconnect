from flask import (
    Flask,
    redirect,
    render_template,
    request,
    url_for
)

from database import (
    create_member,
    delete_member,
    get_all_members,
    get_member_by_id,
    initialize_database,
    update_member
)


app = Flask(__name__)

initialize_database()


@app.route("/")
def home():
    members = get_all_members()

    return render_template(
        "index.html",
        members=members
    )


@app.route("/member/<member_id>")
def member_details(member_id):
    member = get_member_by_id(member_id)

    if member is None:
        return "Member not found", 404

    return render_template(
        "member.html",
        member=member
    )


@app.route(
    "/members/add",
    methods=["GET", "POST"]
)
def add_member():
    error = None
    form_data = {}

    if request.method == "POST":
        form_data = request.form.to_dict()

        member_id = (
            form_data.get("member_id", "")
            .strip()
            .upper()
        )

        name = form_data.get("name", "").strip()
        plan = form_data.get("plan", "").strip()

        date_of_birth = (
            form_data.get("date_of_birth", "")
            .strip()
        )

        form_data["member_id"] = member_id
        form_data["name"] = name

        if not all([
            member_id,
            name,
            plan,
            date_of_birth
        ]):
            error = "Please complete every field."

        else:
            member_created = create_member(
                member_id,
                name,
                plan,
                date_of_birth
            )

            if member_created:
                return redirect(
                    url_for(
                        "member_details",
                        member_id=member_id
                    )
                )

            error = (
                "That member ID already exists. "
                "Please use a different member ID."
            )

    return render_template(
        "add_member.html",
        error=error,
        form_data=form_data
    )


@app.route(
    "/member/<member_id>/edit",
    methods=["GET", "POST"]
)
def edit_member(member_id):
    member = get_member_by_id(member_id)

    if member is None:
        return "Member not found", 404

    error = None
    form_data = member.copy()

    if request.method == "POST":
        form_data = request.form.to_dict()

        name = form_data.get("name", "").strip()
        plan = form_data.get("plan", "").strip()

        date_of_birth = (
            form_data.get("date_of_birth", "")
            .strip()
        )

        form_data["member_id"] = member_id
        form_data["name"] = name

        if not all([
            name,
            plan,
            date_of_birth
        ]):
            error = "Please complete every field."

        else:
            member_updated = update_member(
                member_id,
                member_id,
                name,
                plan,
                date_of_birth
            )

            if member_updated:
                return redirect(
                    url_for(
                        "member_details",
                        member_id=member_id
                    )
                )

            error = "The member could not be updated."

    return render_template(
        "edit_member.html",
        member=member,
        error=error,
        form_data=form_data
    )


@app.post("/member/<member_id>/delete")
def remove_member(member_id):
    member = get_member_by_id(member_id)

    if member is None:
        return "Member not found", 404

    delete_member(member_id)
    return redirect(url_for("home"))


@app.route("/api/members")
def get_members():
    return get_all_members()


@app.route("/api/members/<member_id>")
def get_member(member_id):
    member = get_member_by_id(member_id)

    if member is None:
        return {
            "error": "Member not found"
        }, 404

    return member


if __name__ == "__main__":
    app.run(debug=True)
