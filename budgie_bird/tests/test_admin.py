import datetime
import glob
import os
from unittest import mock
from urllib.error import HTTPError

from django.conf import settings
from django.contrib.auth.models import Permission
from django.contrib.contenttypes.models import ContentType
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from budgie_bird.forms import BirdForm
from budgie_bird.models import (
    Bird,
    BirdCharacteristic,
    BirdCharacteristicSelection,
    Breeder,
    ColorProperty,
)
from budgie_bird.pdf_helper import (
    _build_tree,
    _draw_bird_photo,
    _load_family_tree_birds,
)
from budgie_user.models import BudgieUser


class BirdAppAdminTest(TestCase):
    fixtures = ["test_breeders.json"]
    bird_overview_url = reverse("admin:budgie_bird_bird_changelist")
    add_bird_url = reverse("admin:budgie_bird_bird_add")
    breeder_overview_url = reverse("admin:budgie_bird_breeder_changelist")
    add_breeder_url = reverse("admin:budgie_bird_breeder_add")
    color_overview_url = reverse("admin:budgie_bird_colorproperty_changelist")
    add_color_url = reverse("admin:budgie_bird_colorproperty_add")

    def setUp(self):
        self.admin_credentials = {
            "username": "m.scott",
            "password": "RyanIsMyFriend",
            "first_name": "Micheal",
            "last_name": "Scott",
            "breeding_reg_nr": "DM-01",
            "email": "m.g.scott@dundermifflin.com",
        }
        self.user_credentials = {
            "username": "d.shrute",
            "password": "Monkey",
            "breeding_reg_nr": "Assistant to the DM-01",
            "email": "d.k.shrute@dundermifflin.com",
        }

        self.pybudgie_admin = BudgieUser.objects.create_superuser(
            username=self.admin_credentials["username"],
            password=self.admin_credentials["password"],
            first_name=self.admin_credentials["first_name"],
            last_name=self.admin_credentials["last_name"],
            email=self.admin_credentials["email"],
            breeding_reg_nr=self.admin_credentials["breeding_reg_nr"],
        )
        self.pybudgie_user = BudgieUser.objects.create_user(
            username=self.user_credentials["username"],
            password=self.user_credentials["password"],
            email=self.user_credentials["email"],
            breeding_reg_nr=self.user_credentials["breeding_reg_nr"],
            is_staff=True,
        )
        content_type_bird = ContentType.objects.get_for_model(Bird)
        content_type_breeder = ContentType.objects.get_for_model(Breeder)
        content_type_color = ContentType.objects.get_for_model(ColorProperty)
        content_type_characteristic = ContentType.objects.get_for_model(
            BirdCharacteristic
        )
        content_type_characteristic_selection = ContentType.objects.get_for_model(
            BirdCharacteristicSelection
        )
        permissions = Permission.objects.filter(
            content_type__in=(
                content_type_bird,
                content_type_breeder,
                content_type_color,
                content_type_characteristic,
                content_type_characteristic_selection,
            )
        )
        self.pybudgie_user.user_permissions.set(permissions)

        self.bird_data = {
            "user": 1,
            "ring_number": "5TJJ-12-2018",
            "gender": "male",
            "color": "18.004.003",
            "date_of_birth": "2017-10-02",
            "owner": 1,
            "breeder": 2,
            "is_owned": True,
            "is_for_sale": False,
            "notes": "",
            "photo": "assets/budgie-silhouette.png",
            "color_property": [],
            "split_property": [],
        }

    def tearDown(self):
        for filename in glob.glob(
            "{}/test_test_bird*".format(settings.BIRD_PICTURE_UPLOAD_LOCATION)
        ):
            os.remove(filename)

    def setup_assign_breeders(self, user):
        # Update templates breeders
        for breeder in Breeder.objects.all():
            breeder.user = user
            breeder.save()

    def test_draw_bird_photo_returns_false_on_404(self):
        """Test that missing remote photos do not break PDF rendering."""
        bird = mock.Mock()
        bird.photo = mock.Mock()
        bird.photo.name = "assets/budgie-silhouette.png"
        bird.photo.url = "https://example.invalid/photo.png"
        bird.photo.storage = mock.Mock()

        with mock.patch(
            "budgie_bird.pdf_helper.urlopen",
            side_effect=HTTPError(
                "https://example.invalid/photo.png", 404, "Not Found", None, None
            ),
        ):
            self.assertFalse(_draw_bird_photo(mock.Mock(), bird, 0, 0, 100))

    def test_draw_bird_photo_reuses_cached_image(self):
        """Test that an image URL is loaded only once per PDF export."""
        bird = mock.Mock()
        bird.photo = mock.Mock()
        bird.photo.name = "assets/budgie-silhouette.png"
        bird.photo.url = "https://example.invalid/photo.png"

        with open(
            "{}/../budgie_bird/fixtures/testpic.png".format(settings.BASE_DIR), "rb"
        ) as image_file:
            response = mock.MagicMock()
            response.__enter__.return_value = response
            response.__exit__.return_value = False
            response.read.return_value = image_file.read()

        with mock.patch(
            "budgie_bird.pdf_helper.urlopen", return_value=response
        ) as mocked_urlopen:
            image_cache = {}
            self.assertTrue(
                _draw_bird_photo(mock.Mock(), bird, 0, 0, 100, image_cache=image_cache)
            )
            self.assertTrue(
                _draw_bird_photo(mock.Mock(), bird, 0, 0, 100, image_cache=image_cache)
            )

        self.assertEqual(mocked_urlopen.call_count, 1)

    def test_family_tree_ancestors_are_loaded_without_lazy_queries(self):
        """Test that rendering the loaded tree does not query each ancestor."""
        grandparent = Bird.objects.create(
            user=self.pybudgie_user, ring_number="GRANDPARENT"
        )
        father = Bird.objects.create(
            user=self.pybudgie_user, ring_number="FATHER", father=grandparent
        )
        bird = Bird.objects.create(
            user=self.pybudgie_user, ring_number="CHICK", father=father
        )

        loaded_bird = _load_family_tree_birds([bird])[0]
        with self.assertNumQueries(0):
            tree = _build_tree(loaded_bird)

        self.assertEqual(tree["children"][0]["bird"].ring_number, "FATHER")
        self.assertEqual(
            tree["children"][0]["children"][0]["bird"].ring_number, "GRANDPARENT"
        )

    def test_admin_bird_add_by_admin(self):
        """Test if the admin can add a new bird"""
        self.setup_assign_breeders(self.pybudgie_admin)
        self.client.login(
            username=self.admin_credentials["username"],
            password=self.admin_credentials["password"],
        )

        view_page = self.client.get(self.add_bird_url)
        self.assertEqual(view_page.status_code, 200)
        self.assertEqual(0, Bird.objects.count())

        new_bird = self.bird_data

        # Add this because of the inline forms
        new_bird.update({"birdphotos-TOTAL_FORMS": 1, "birdphotos-INITIAL_FORMS": 0})

        new_bird["user"] = self.pybudgie_admin.pk
        response = self.client.post(self.add_bird_url, new_bird)
        self.assertEqual(response.status_code, 302)
        self.assertRedirects(response, self.bird_overview_url)

        bird = Bird.objects.get(ring_number=self.bird_data["ring_number"])
        self.assertIsInstance(bird, Bird)
        self.assertEqual(bird.user, self.pybudgie_admin)
        self.assertEqual(1, Bird.objects.count())

    def test_admin_bird_add_cannot_die_before_born_date(self):
        """Test if the cannot-die-before-birthdate check throws an error on invalid input"""
        self.setup_assign_breeders(self.pybudgie_user)
        self.client.login(
            username=self.user_credentials["username"],
            password=self.user_credentials["password"],
        )

        view_page = self.client.get(self.add_bird_url)
        self.assertEqual(view_page.status_code, 200)
        self.assertEqual(0, Bird.objects.count())

        spullen_bird = {
            "ring_number": "5TJJ-12-2010",
            "gender": "male",
            "color": "18.004.003",
            "date_of_birth": "2017-10-02",
            "date_of_death": "2015-10-02",
            "owner": 1,
            "breeder": 2,
            "is_owned": True,
            "is_for_sale": False,
            "notes": "",
            "photo": "assets/budgie-silhouette.png",
            "color_property": [],
            "split_property": [],
        }
        response = self.client.post(self.add_bird_url, spullen_bird)
        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response, "Een vogel kan niet doodgaan voordat het geboren is"
        )  # FIXME: Test for English, @override_settings(LANGUAGE_CODE="en") doesnt seem to work

    def test_bird_form_date_of_death(self):
        """Test if the cannot-die-before-birthdate check works"""
        spullen_bird = {
            "user": 1,
            "ring_number": "5TJJ-12-2010",
            "gender": "male",
            "color": "18.004.003",
            "date_of_birth": "2017-10-02",
            "date_of_death": "2015-10-02",
            "owner": 1,
            "breeder": 2,
            "is_owned": True,
            "is_for_sale": False,
            "notes": "",
            "photo": "assets/budgie-silhouette.png",
            "color_property": [],
            "split_property": [],
        }
        form = BirdForm(spullen_bird)
        self.assertFalse(form.is_valid())
        self.assertFormError(form, "date_of_death", [])

        goeie_bird = {
            "user": 1,
            "ring_number": "5TJJ-12-2010",
            "gender": "male",
            "color": "18.004.003",
            "date_of_birth": "2017-10-02",
            "date_of_death": "2019-10-02",
            "owner": 1,
            "breeder": 2,
            "is_owned": True,
            "is_for_sale": False,
            "notes": "",
            "photo": "assets/budgie-silhouette.png",
            "color_property": [],
            "split_property": [],
        }
        form = BirdForm(goeie_bird)
        self.assertTrue(form.is_valid())

    def test_admin_user_without_group_or_permission(self):
        """Test if a staff user without the proper permissions gets a 403"""

        content_type = ContentType.objects.get_for_model(Bird)
        for permission in Permission.objects.filter(content_type=content_type):
            self.pybudgie_user.user_permissions.remove(permission)

        self.client.login(
            username=self.user_credentials["username"],
            password=self.user_credentials["password"],
        )
        view_page = self.client.get(self.add_bird_url)
        self.assertEqual(view_page.status_code, 403)

    def test_admin_bird_add_by_user(self):
        """Test if a normal user can add a new bird"""
        self.setup_assign_breeders(self.pybudgie_user)
        self.client.login(
            username=self.user_credentials["username"],
            password=self.user_credentials["password"],
        )

        # Try to insert a bird with Michaels data (Oh you sneaky bastard!!)
        new_bird = self.bird_data
        new_bird["user"] = self.pybudgie_admin.pk  # Oehlala!
        response = self.client.post(self.add_bird_url, self.bird_data)
        self.assertEqual(response.status_code, 302)  # Redirected, probably to the index

        bird = Bird.objects.get(ring_number=self.bird_data["ring_number"])
        self.assertIsInstance(bird, Bird)
        self.assertNotEqual(bird.user, self.pybudgie_admin)
        self.assertEqual(bird.user, self.pybudgie_user)
        self.assertEqual(1, Bird.objects.count())

    def test_admin_bird_photo_preview(self):
        """Test if the birdpreview is displayed"""
        self.setup_assign_breeders(self.pybudgie_user)
        self.client.login(
            username=self.user_credentials["username"],
            password=self.user_credentials["password"],
        )

        new_bird = self.bird_data
        new_bird["user"] = self.pybudgie_user.pk  # Oehlala!
        response = self.client.post(self.add_bird_url, self.bird_data)
        self.assertEqual(response.status_code, 302)  # Redirected, probably to the index
        response = self.client.get(self.bird_overview_url)
        self.assertContains(response, 'class="birdpreview"')
        self.assertContains(response, settings.BIRD_PICTURE_DEFAULT)

    def test_admin_bird_photo_upload_test(self):
        """Test if user can attach a photo"""
        self.setup_assign_breeders(self.pybudgie_user)
        self.client.login(
            username=self.user_credentials["username"],
            password=self.user_credentials["password"],
        )

        photo_filename = "test_test_bird{}.png".format(
            datetime.datetime.now().timestamp()
        )
        photo_data = open(
            "{}/../budgie_bird/fixtures/testpic.png".format(settings.BASE_DIR), "rb"
        ).read()
        photo = SimpleUploadedFile(photo_filename, photo_data)

        new_bird = self.bird_data
        new_bird["photo"] = photo
        response = self.client.post(self.add_bird_url, new_bird)
        self.assertEqual(response.status_code, 302)

        response = self.client.get(self.bird_overview_url)
        self.assertContains(response, 'class="birdpreview"')
        self.assertContains(response, photo_filename)  # Test for the filename
        self.assertNotContains(
            response, settings.BIRD_PICTURE_DEFAULT
        )  # We dont want the default

    def test_bird_get_queryset_mixin_called(self):
        """Test if the BudgieUser mixin is used in the admin"""

        self.client.login(
            username=self.user_credentials["username"],
            password=self.user_credentials["password"],
        )

        with mock.patch("budgie_user.mixins.BudgieUserMixin.get_queryset") as mocked:
            response = self.client.get(self.bird_overview_url)
            mocked.assert_called_once()

            self.assertEqual(str(response.context["user"]), "d.shrute")
            self.assertEqual(response.status_code, 200)

    def test_admin_userfilter_mixin_working_for_user(self):
        """Test if the BudgieUser filter mixin is called in the admin"""

        Bird.objects.create(user=self.pybudgie_user, ring_number="5TJJ-2802-2021")
        Bird.objects.create(user=self.pybudgie_user, ring_number="5TJJ-0801-2021")
        Bird.objects.create(user=self.pybudgie_user, ring_number="5TJJ-2710-2021")
        Bird.objects.create(user=self.pybudgie_admin, ring_number="5TJJ-2011-2021")

        self.client.login(
            username=self.user_credentials["username"],
            password=self.user_credentials["password"],
        )
        response = self.client.get(self.bird_overview_url)
        self.assertContains(response, "5TJJ-2802-2021")
        self.assertContains(response, "5TJJ-0801-2021")
        self.assertContains(response, "5TJJ-2710-2021")
        self.assertNotContains(response, "5TJJ-2011-2021")

    def test_admin_userfilter_mixin_admin_user(self):
        """Test if the BudgieUser does not limit the administrator user"""

        Bird.objects.create(user=self.pybudgie_admin, ring_number="6TJJ-1-2021")
        Bird.objects.create(user=self.pybudgie_user, ring_number="6TJJ-2-2021")
        Bird.objects.create(user=self.pybudgie_user, ring_number="6TJJ-3-2021")
        Bird.objects.create(user=self.pybudgie_admin, ring_number="6TJJ-4-2021")

        self.client.login(
            username=self.admin_credentials["username"],
            password=self.admin_credentials["password"],
        )
        response = self.client.get(self.bird_overview_url)
        self.assertContains(response, "6TJJ-1-2021")
        self.assertContains(response, "6TJJ-2-2021")
        self.assertContains(response, "6TJJ-3-2021")
        self.assertContains(response, "6TJJ-4-2021")

    def test_admin_userfilter_color(self):
        """Test if the BudgieUsers colorlist is limited to the current user"""

        ColorProperty.objects.create(
            user=self.pybudgie_user, color_name="DarkBlue", rank=1
        )
        ColorProperty.objects.create(
            user=self.pybudgie_user, color_name="DarkYellow", rank=3
        )
        ColorProperty.objects.create(
            user=self.pybudgie_admin, color_name="DarkPink", rank=4
        )

        self.client.login(
            username=self.user_credentials["username"],
            password=self.user_credentials["password"],
        )
        response = self.client.get(self.add_bird_url)
        self.assertNotContains(response, "DarkPink")
        self.assertContains(response, "DarkBlue")
        self.assertContains(response, "DarkYellow")

    def test_admin_display_age_calculation(self):
        """Test if the age calculation works (also test the minus-zero clause)"""

        for num in range(1, 13):
            stringnum = "{:02d}".format(num)
            Bird.objects.create(
                user=self.pybudgie_user,
                ring_number="5TJJ-2802-20{}".format(stringnum),
                date_of_birth="2018-{}-14".format(stringnum),
            ),

        self.client.login(
            username=self.user_credentials["username"],
            password=self.user_credentials["password"],
        )
        response = self.client.get(self.bird_overview_url)
        self.assertContains(response, "jaren")  # FIXME, test in English

    def test_bird_csv_export(self):
        """Test if the CSV-export works"""

        testbirds = [
            Bird.objects.create(user=self.pybudgie_user, ring_number="5TJJ-2802-2021"),
            Bird.objects.create(user=self.pybudgie_user, ring_number="5TJJ-0801-2021"),
            Bird.objects.create(user=self.pybudgie_user, ring_number="5TJJ-2710-2021"),
        ]

        self.client.login(
            username=self.user_credentials["username"],
            password=self.user_credentials["password"],
        )

        post_data = {
            "action": "export_as_csv",
            "_selected_action": [b.pk for b in testbirds],
        }
        response = self.client.post(self.bird_overview_url, post_data)

        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            "id,user,ring_number,gender,color,date_of_birth,date_of_death,father,"
            "mother,breeder,owner,is_owned,is_for_sale,notes,photo",
        )
        self.assertContains(response, "5TJJ-2802-2021")
        self.assertContains(response, "5TJJ-0801-2021")
        self.assertContains(response, "5TJJ-2710-2021")
        self.assertEqual(response.headers["Content-Type"], "text/csv")

    def test_bird_csv_all_export(self):
        """Test if the all CSV-export works"""

        self.skipTest("Deze test moet nog gefixt worden")

        testbirds = [
            Bird.objects.create(user=self.pybudgie_user, ring_number="5TJJ-2802-2021"),
            Bird.objects.create(user=self.pybudgie_user, ring_number="5TJJ-2802-2022"),
            Bird.objects.create(user=self.pybudgie_user, ring_number="5TJJ-2802-2023"),
            Bird.objects.create(user=self.pybudgie_user, ring_number="5TJJ-0801-2021"),
            Bird.objects.create(user=self.pybudgie_user, ring_number="5TJJ-2710-2021"),
            Bird.objects.create(user=self.pybudgie_user, ring_number="5TJJ-1805-2021"),
        ]

        self.client.login(
            username=self.user_credentials["username"],
            password=self.user_credentials["password"],
        )

        post_data = {
            "action": "export_all_as_csv",
            "_selected_action": [testbirds[0].pk],
        }
        response = self.client.post(self.bird_overview_url, post_data)

        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            "id,user,ring_number,gender,color,date_of_birth,date_of_death,father,"
            "mother,breeder,owner,is_owned,is_for_sale,notes,photo",
        )
        for bird in testbirds:
            self.assertContains(response, bird.ring_number)
        self.assertEqual(response.headers["Content-Type"], "text/csv")

    def test_bird_family_tree_pdf_export_without_notes(self):
        """Test that the family tree action returns a PDF without notes."""
        father = Bird.objects.create(
            user=self.pybudgie_user, ring_number="FATHER", notes="Father note"
        )
        bird = Bird.objects.create(
            user=self.pybudgie_user,
            ring_number="CHICK",
            father=father,
            notes="Bird note",
        )
        self.client.login(
            username=self.user_credentials["username"],
            password=self.user_credentials["password"],
        )

        response = self.client.post(
            self.bird_overview_url,
            {
                "action": "export_family_tree_pdf",
                "_selected_action": [bird.pk],
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["Content-Type"], "application/pdf")
        self.assertTrue(response.content.startswith(b"%PDF"))
        self.assertNotIn(b"Bird note", response.content)

    def test_bird_family_tree_pdf_export_with_notes(self):
        """Test that the family tree action can include notes."""
        bird = Bird.objects.create(
            user=self.pybudgie_user, ring_number="CHICK", notes="Bird note"
        )
        self.client.login(
            username=self.user_credentials["username"],
            password=self.user_credentials["password"],
        )

        response = self.client.post(
            self.bird_overview_url,
            {
                "action": "export_family_tree_pdf_with_notes",
                "_selected_action": [bird.pk],
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["Content-Type"], "application/pdf")
        self.assertIn(b"Bird note", response.content)

    def test_bird_family_tree_pdf_extra_information_includes_characteristics(self):
        characteristic = BirdCharacteristic.objects.create(
            name="Temperament",
            **{f"description_{level}": f"Description {level}" for level in range(4)},
        )
        bird = Bird.objects.create(
            user=self.pybudgie_user, ring_number="CHICK", notes="Bird note"
        )
        BirdCharacteristicSelection.objects.create(
            bird=bird, characteristic=characteristic, selected_grade=2
        )
        self.client.login(
            username=self.user_credentials["username"],
            password=self.user_credentials["password"],
        )

        response = self.client.post(
            self.bird_overview_url,
            {
                "action": "export_family_tree_pdf",
                "_selected_action": [bird.pk],
            },
        )
        self.assertNotIn(b"Description 2", response.content)
        response = self.client.post(
            self.bird_overview_url,
            {
                "action": "export_family_tree_pdf_with_notes",
                "_selected_action": [bird.pk],
            },
        )
        self.assertIn(b"Description 2", response.content)
        self.assertIn(b"Bird note", response.content)

    def test_bird_excel_export(self):
        """Test if the Excel-export page returns an excel document"""

        bird_export_url = "{}export_file/".format(
            reverse("admin:budgie_bird_birdproxy_changelist")
        )

        self.client.login(
            username=self.user_credentials["username"],
            password=self.user_credentials["password"],
        )

        Bird.objects.create(user=self.pybudgie_user, ring_number="5TJJ-2802-2023"),
        Bird.objects.create(user=self.pybudgie_user, ring_number="5TJJ-0801-2021"),
        Bird.objects.create(user=self.pybudgie_user, ring_number="5TJJ-2710-2021"),
        Bird.objects.create(user=self.pybudgie_user, ring_number="5TJJ-1805-2021"),

        view_response = self.client.get(bird_export_url)
        self.assertEqual(view_response.status_code, 200)

        post_data = {"submit": "Nu exporteren"}
        post_response = self.client.post(bird_export_url, post_data)

        self.assertEqual(post_response.status_code, 200)
        self.assertEqual(
            post_response.headers["Content-Type"],
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )

    def test_admin_bird_familytree_pdf_urls(self):
        """Test that the family tree detail page exposes PDF actions."""
        self.client.login(
            username=self.user_credentials["username"],
            password=self.user_credentials["password"],
        )

        bird = Bird.objects.create(user=self.pybudgie_user, ring_number="DETAIL-PDF")
        response = self.client.get(
            reverse("admin:budgie_bird_bird_familytree", kwargs={"object_id": bird.pk})
        )

        self.assertContains(
            response,
            reverse("admin:budgie_bird_bird_familytree_pdf", args=[bird.pk]),
        )
        self.assertContains(
            response,
            reverse("admin:budgie_bird_bird_familytree_pdf_with_notes", args=[bird.pk]),
        )

    def test_admin_bird_familytree(self):
        """Test if user can view a birds familytree"""

        self.client.login(
            username=self.user_credentials["username"],
            password=self.user_credentials["password"],
        )

        bird_henk = Bird.objects.create(
            user=self.pybudgie_user, ring_number="D", gender=Bird.Gender.MALE
        )
        bird_mother = Bird.objects.create(user=self.pybudgie_user, ring_number="M")
        bird_father = Bird.objects.create(user=self.pybudgie_user, ring_number="F")
        bird_henk.father = bird_father
        bird_henk.mother = bird_mother
        bird_henk.save()

        response = self.client.get(
            reverse(
                "admin:budgie_bird_bird_familytree", kwargs={"object_id": bird_henk.pk}
            )
        )
        self.assertContains(response, "Treant(familyTreeConfig)")
        # Test the tree notation
        self.assertContains(
            response,
            "nodeStructure: {'HTMLclass': 'pyBudgie_male', 'text': {'name': 'D', 'desc': '",
        )
        self.assertEqual(response.status_code, 200)

    def test_admin_bird_familytree_has_zoom_viewer(self):
        """The family tree is shown in a zoomable viewport with controls"""
        self.client.login(
            username=self.user_credentials["username"],
            password=self.user_credentials["password"],
        )
        bird = Bird.objects.create(user=self.pybudgie_user, ring_number="ZOOM")

        response = self.client.get(
            reverse("admin:budgie_bird_bird_familytree", args=[bird.pk])
        )

        self.assertContains(response, 'id="family_tree_viewport"')
        self.assertContains(response, "js/familytree_zoom.js")
        self.assertContains(response, 'scrollbar: "resize"')
        self.assertContains(response, "onTreeLoaded")
        self.assertContains(response, 'title="Inzoomen"')
        self.assertContains(response, 'title="Uitzoomen"')
        self.assertContains(response, ">Passend<")

    def test_admin_bird_familytree_extra_information_uses_newlines(self):
        characteristic = BirdCharacteristic.objects.create(
            name="Tail",
            description_0="Not applicable",
            description_1="Returns",
            description_2="Does not return",
            description_3="Missing",
        )
        bird = Bird.objects.create(
            user=self.pybudgie_user, ring_number="WITH-CHARACTERISTIC", notes="Remark"
        )
        BirdCharacteristicSelection.objects.create(
            bird=bird, characteristic=characteristic, selected_grade=2
        )
        self.client.login(
            username=self.user_credentials["username"],
            password=self.user_credentials["password"],
        )

        response = self.client.get(
            reverse("admin:budgie_bird_bird_familytree", args=[bird.pk])
            + "?include_extra=1"
        )

        self.assertContains(response, r"\nNotities: Remark")
        self.assertContains(response, r"\nTail: Does not return")
        self.assertNotContains(response, "<br>Notities")

    def test_admin_bird_familytree_non_existing_bird(self):
        """Test if user can view a birds familytree"""

        self.client.login(
            username=self.user_credentials["username"],
            password=self.user_credentials["password"],
        )
        response = self.client.get(
            reverse("admin:budgie_bird_bird_familytree", kwargs={"object_id": 28021986})
        )
        self.assertEqual(response.status_code, 302)

        response = self.client.get(
            reverse(
                "admin:budgie_bird_bird_familytree", kwargs={"object_id": 28021986}
            ),
            follow=True,
        )
        self.assertContains(
            response, "bestaat niet"
        )  # FIXME: Test for English, @override_settings(LANGUAGE_CODE="en") doesnt seem to work

    def test_bird_mark_as_owned(self):
        """Test if the Mark as owned admin action works"""

        Bird.objects.create(
            user=self.pybudgie_user, ring_number="5TJJ-2802-2022", is_owned=False
        ),
        selected_birds = [
            Bird.objects.create(
                user=self.pybudgie_user, ring_number="5TJJ-0801-2022", is_owned=False
            ),
            Bird.objects.create(
                user=self.pybudgie_user, ring_number="5TJJ-2710-2022", is_owned=False
            ),
        ]

        self.client.login(
            username=self.user_credentials["username"],
            password=self.user_credentials["password"],
        )

        post_data = {
            "action": "mark_as_owned",
            "_selected_action": [b.pk for b in selected_birds],
        }
        response = self.client.post(self.bird_overview_url, post_data, follow=True)

        self.assertContains(
            response, "gemarkeerd als In bezit"
        )  # FIXME: Test for English, @override_settings(LANGUAGE_CODE="en") doesnt seem to work
        self.assertEqual(3, Bird.objects.filter(user=self.pybudgie_user).count())
        self.assertEqual(
            2, Bird.objects.filter(user=self.pybudgie_user, is_owned=True).count()
        )
        self.assertTrue(Bird.objects.get(ring_number="5TJJ-0801-2022").is_owned)
        self.assertTrue(Bird.objects.get(ring_number="5TJJ-2710-2022").is_owned)
        self.assertFalse(Bird.objects.get(ring_number="5TJJ-2802-2022").is_owned)

    def test_bird_mark_as_for_sale(self):
        """Test if the For Sale action works in the admin"""

        Bird.objects.create(user=self.pybudgie_user, ring_number="Dunder Mifflin"),
        sale_bird = Bird.objects.create(user=self.pybudgie_user, ring_number="Staples")

        self.client.login(
            username=self.user_credentials["username"],
            password=self.user_credentials["password"],
        )

        post_data = {
            "action": "mark_as_for_sale",
            "_selected_action": [sale_bird.pk],
        }
        response = self.client.post(self.bird_overview_url, post_data, follow=True)

        self.assertContains(
            response, "gemarkeerd als Te koop"
        )  # FIXME: Test for English, @override_settings(LANGUAGE_CODE="en") doesnt seem to work
        self.assertEqual(2, Bird.objects.filter(user=self.pybudgie_user).count())
        self.assertTrue(Bird.objects.get(ring_number="Staples").is_for_sale)
        self.assertFalse(Bird.objects.get(ring_number="Dunder Mifflin").is_for_sale)

    def test_admin_breeders(self):
        """Test if the admin can view the breeders"""
        self.setup_assign_breeders(self.pybudgie_admin)
        self.client.login(
            username=self.admin_credentials["username"],
            password=self.admin_credentials["password"],
        )

        view_page = self.client.get(self.breeder_overview_url)
        self.assertEqual(view_page.status_code, 200)

    def test_admin_colors(self):
        """Test if a user can access colors"""
        self.client.login(
            username=self.user_credentials["username"],
            password=self.user_credentials["password"],
        )

        view_page = self.client.get(self.color_overview_url)
        self.assertEqual(view_page.status_code, 200)
        view_page = self.client.get(self.add_color_url)
        self.assertEqual(view_page.status_code, 200)

    def test_admin_changeform_family_tree_links(self):
        """Test if the familytree button on the detail-view works"""
        self.setup_assign_breeders(self.pybudgie_user)
        self.client.login(
            username=self.user_credentials["username"],
            password=self.user_credentials["password"],
        )

        birdie = Bird.objects.create(
            ring_number="HENK", color=1, user=self.pybudgie_user
        )
        bird_change_url = reverse("admin:budgie_bird_bird_change", args=[birdie.pk])
        response = self.client.get(bird_change_url)
        self.assertContains(
            response, reverse("admin:budgie_bird_bird_familytree", args=[birdie.pk])
        )

    def test_admin_bird_characteristic_options_include_descriptions(self):
        characteristic = BirdCharacteristic.objects.create(
            name="Tail",
            description_0="Not applicable",
            description_1="Returns",
            description_2="Does not return",
            description_3="Missing",
        )
        bird = Bird.objects.create(user=self.pybudgie_user, ring_number="CHARACTERISTIC")
        self.client.login(
            username=self.user_credentials["username"],
            password=self.user_credentials["password"],
        )

        response = self.client.get(
            reverse("admin:budgie_bird_bird_change", args=[bird.pk])
        )

        self.assertContains(response, characteristic.name)
        self.assertContains(response, "Not applicable")
        self.assertContains(response, "Does not return")
        self.assertContains(response, "characteristic-options")
        self.assertContains(
            response, 'onchange="window.updateCharacteristicGradeLabels(this);"'
        )
