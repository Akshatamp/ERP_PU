import re
from datetime import datetime

from rest_framework import serializers
from rest_framework_simplejwt.exceptions import AuthenticationFailed
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from utils.swagger import LiveExampleMeta
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from .models import Role, ModulePermission, CustomUser


class RoleSerializer(serializers.ModelSerializer):
    class Meta(metaclass=LiveExampleMeta):
        model = Role
        fields = ['id', 'name', 'display_name', 'description', 'hierarchy_level']
        read_only_fields = ['id']
        swagger_schema_fields = {
            'example': {
                'name': 'exam_coordinator',
                'display_name': 'Exam Coordinator',
                'description': 'Coordinates examination activities across departments',
                'hierarchy_level': 5,
            }
        }

    def validate_name(self, value):
        if not value.islower() or ' ' in value:
            raise serializers.ValidationError("Name must be a lowercase code without spaces (e.g. 'custom_role').")
        if Role.objects.filter(name=value).exists():
            raise serializers.ValidationError("A role with this name already exists.")
        return value

    def validate_hierarchy_level(self, value):
        if value < 1:
            raise serializers.ValidationError("Hierarchy level must be a positive integer.")
        return value


class ModulePermissionSerializer(serializers.ModelSerializer):
    role_name = serializers.CharField(source='role.display_name', read_only=True)
    institution_name = serializers.CharField(source='institution.short_name', read_only=True)
    
    class Meta:
        model = ModulePermission
        fields = [
            'id', 'role', 'role_name', 'institution', 'institution_name', 'module',
            'can_create', 'can_view', 'can_update', 'can_delete', 'can_approve', 'can_export'
        ]
        read_only_fields = ['id']


class UserRegistrationSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, required=True, style={'input_type': 'password'})
    password_confirm = serializers.CharField(write_only=True, required=False, allow_blank=True, style={'input_type': 'password'})
    role_id = serializers.IntegerField(write_only=True)
    institution = serializers.IntegerField(write_only=True, required=False, allow_null=True)

    class Meta(metaclass=LiveExampleMeta):
        model = CustomUser
        fields = [
            'email', 'username', 'first_name', 'last_name', 'role_id',
            'phone', 'password', 'password_confirm', 'institution'
        ]
        swagger_schema_fields = {
            'example': {
                'email': 'ramesh.kumar@puc.edu',
                'username': 'ramesh.kumar',
                'first_name': 'Ramesh',
                'last_name': 'Kumar',
                'role_id': 4,
                'phone': '+919876543210',
                'password': 'ChangeMe@123',
                'password_confirm': 'ChangeMe@123',
                'institution': 1,
            }
        }

    def validate_password(self, value):
        if len(value) < 8:
            raise serializers.ValidationError("Password must be at least 8 characters long.")
        if not any(char.isalpha() for char in value):
            raise serializers.ValidationError("Password must contain at least one letter.")
        if not any(char.isdigit() for char in value):
            raise serializers.ValidationError("Password must contain at least one number.")
        validate_password(value)
        return value
    
    def validate(self, attrs):
        password = attrs.get('password')
        password_confirm = attrs.get('password_confirm')
        if password and password_confirm and password != password_confirm:
            raise serializers.ValidationError({"password_confirm": "Password fields didn't match."})
        return attrs
    
    def validate_role_id(self, value):
        if not Role.objects.filter(id=value).exists():
            raise serializers.ValidationError("Invalid role ID.")
        return value
    
    def create(self, validated_data):
        validated_data.pop('password_confirm', None)
        role_id = validated_data.pop('role_id')
        institution_id = validated_data.pop('institution', None)
        role = Role.objects.get(id=role_id)

        user_data = {
            'email': validated_data['email'],
            'username': validated_data['username'],
            'first_name': validated_data['first_name'],
            'last_name': validated_data['last_name'],
            'role': role,
            'password': validated_data['password'],
            'phone': validated_data.get('phone', '')
        }

        if institution_id:
            from institution.models import Institution
            institution = Institution.objects.get(id=institution_id)
            user_data['institution'] = institution

        user = CustomUser.objects.create_user(**user_data)
        return user


class UserListSerializer(serializers.ModelSerializer):
    # Machine-readable role for frontend routing; keep role_name for display.
    role = serializers.CharField(source='role.name', read_only=True)
    role_name = serializers.CharField(source='role.display_name', read_only=True)
    role_hierarchy = serializers.IntegerField(source='role.hierarchy_level', read_only=True)
    institution_name = serializers.CharField(source='institution.short_name', read_only=True, default=None)
    institution_full_name = serializers.CharField(source='institution.name', read_only=True, default=None)
    institution_logo = serializers.SerializerMethodField()
    student_profile = serializers.SerializerMethodField()
    employee_profile = serializers.SerializerMethodField()

    class Meta:
        model = CustomUser
        fields = [
            'id', 'email', 'username', 'first_name', 'last_name', 'role', 'role_name',
            'role_hierarchy', 'institution', 'institution_name', 'institution_full_name', 'institution_logo', 'phone', 'profile_picture', 'is_active', 'is_staff',
            'is_verified', 'created_at', 'updated_at', 'student_profile', 'employee_profile'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']

    def get_institution_logo(self, obj):
        logo = getattr(obj.institution, 'logo', None) if obj.institution else None
        if not logo:
            return None
        request = self.context.get('request')
        try:
            url = logo.url
            if request is not None:
                return request.build_absolute_uri(url)
            return url
        except ValueError:
            return None

    def get_student_profile(self, obj):
        try:
            if hasattr(obj, 'student_profile') and obj.student_profile:
                return {
                    'id': obj.student_profile.id,
                    'student_id': obj.student_profile.student_id,
                    'roll_number': obj.student_profile.roll_number,
                    'academic_year': obj.student_profile.academic_year.id if obj.student_profile.academic_year else None,
                    'program': obj.student_profile.program.id if obj.student_profile.program else None,
                    'current_year': obj.student_profile.current_year.id if obj.student_profile.current_year else None,
                    'current_section': obj.student_profile.current_section.id if obj.student_profile.current_section else None,
                }
        except Exception:
            pass
        return None

    def get_employee_profile(self, obj):
        # Consumed by pages like Mark Attendance, which resolve the user's
        # department through employee_profile.department (as {id, name})
        try:
            if hasattr(obj, 'employee_profile') and obj.employee_profile:
                dept = getattr(obj.employee_profile, 'department', None)
                return {
                    'id': obj.employee_profile.id,
                    'employee_id': obj.employee_profile.employee_id,
                    'department': {'id': dept.id, 'name': dept.name} if dept else None,
                }
        except Exception:
            pass
        return None


class UserDetailSerializer(serializers.ModelSerializer):
    role = RoleSerializer(read_only=True)
    role_id = serializers.IntegerField(write_only=True)
    student_profile = serializers.SerializerMethodField()

    class Meta:
        model = CustomUser
        fields = [
            'id', 'email', 'username', 'first_name', 'last_name', 'role', 'role_id',
            'phone', 'profile_picture', 'is_active', 'is_staff', 'is_verified',
            'created_at', 'updated_at', 'student_profile'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']

    def get_student_profile(self, obj):
        try:
            if hasattr(obj, 'student_profile') and obj.student_profile:
                return {
                    'id': obj.student_profile.id,
                    'student_id': obj.student_profile.student_id,
                    'roll_number': obj.student_profile.roll_number,
                    'academic_year': obj.student_profile.academic_year.id if obj.student_profile.academic_year else None,
                    'program': obj.student_profile.program.id if obj.student_profile.program else None,
                    'current_year': obj.student_profile.current_year.id if obj.student_profile.current_year else None,
                    'current_section': obj.student_profile.current_section.id if obj.student_profile.current_section else None,
                }
        except Exception:
            pass
        return None


class UserUpdateSerializer(serializers.ModelSerializer):
    # Make role_id writable for updates
    role_id = serializers.IntegerField(write_only=True, required=False)

    class Meta(metaclass=LiveExampleMeta):
        model = CustomUser
        fields = ['first_name', 'last_name', 'email', 'username', 'phone', 'profile_picture', 'role_id', 'is_active']
        swagger_schema_fields = {
            'example': {
                'first_name': 'Ramesh',
                'last_name': 'Kumar',
                'email': 'ramesh.kumar@puc.edu',
                'username': 'ramesh.kumar',
                'phone': '+919876543210',
                'profile_picture': 'profile_pics/ramesh.jpg',
                'role_id': 4,
                'is_active': False,
            }
        }

    def validate_phone(self, value):
        """Allow empty phone or validate format, with clear error message"""
        if not value or value.strip() == '':
            return ''
        # If provided, the model's RegexValidator will handle format validation
        return value

    def validate_email(self, value):
        """Emails are no longer unique (siblings may share a parent's email);
        just normalize. Login disambiguates via username."""
        if not value or not value.strip():
            raise serializers.ValidationError("Email is required")
        return value.strip()

    def validate_username(self, value):
        """Validate username is unique when updating"""
        if not value or not value.strip():
            raise serializers.ValidationError("Username is required")
        user_id = self.context.get('user_id')
        if user_id:
            if CustomUser.objects.filter(username__iexact=value.strip()).exclude(id=user_id).exists():
                raise serializers.ValidationError("This username is already in use by another user")
        return value.strip()

    def update(self, instance, validated_data):
        # Handle role_id separately if provided
        role_id = validated_data.pop('role_id', None)
        if role_id:
            try:
                role = Role.objects.get(id=role_id)
                instance.role = role
            except Role.DoesNotExist:
                pass

        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()
        return instance


class ChangePasswordSerializer(serializers.Serializer):
    old_password = serializers.CharField(required=True, style={'input_type': 'password'})
    new_password = serializers.CharField(required=True, style={'input_type': 'password'})
    new_password_confirm = serializers.CharField(required=True, style={'input_type': 'password'})

    class Meta:
        swagger_schema_fields = {
            'example': {
                'old_password': 'ChangeMe@123',
                'new_password': 'NewPass@456',
                'new_password_confirm': 'NewPass@456',
            }
        }

    def validate_old_password(self, value):
        user = self.context['request'].user
        if not user.check_password(value):
            raise serializers.ValidationError("Old password is incorrect.")
        return value
    
    def validate_new_password(self, value):
        if len(value) < 8:
            raise serializers.ValidationError("Password must be at least 8 characters long.")
        if not any(char.isalpha() for char in value):
            raise serializers.ValidationError("Password must contain at least one letter.")
        if not any(char.isdigit() for char in value):
            raise serializers.ValidationError("Password must contain at least one number.")
        validate_password(value)
        return value
    
    def validate(self, attrs):
        if attrs['new_password'] != attrs['new_password_confirm']:
            raise serializers.ValidationError({"new_password_confirm": "Password fields didn't match."})
        return attrs
    
    def save(self, **kwargs):
        user = self.context['request'].user
        user.set_password(self.validated_data['new_password'])
        user.save()
        return user


class ForgotPasswordSerializer(serializers.Serializer):
    """
    Self-service password reset verified by registered email + date of birth.
    All verification failures raise
    the same generic error so the response never reveals whether an email
    exists in the system.
    """
    email = serializers.EmailField(required=True)
    date_of_birth = serializers.DateField(required=True)
    new_password = serializers.CharField(write_only=True, required=True, style={'input_type': 'password'})
    new_password_confirm = serializers.CharField(write_only=True, required=True, style={'input_type': 'password'})

    GENERIC_ERROR = "Invalid email or date of birth. Please check your details or contact your administrator."

    class Meta(metaclass=LiveExampleMeta):
        swagger_schema_fields = {
            'example': {
                'email': 'student@puc.edu',
                'date_of_birth': '2008-01-15',
                'new_password': 'NewPass@123',
                'new_password_confirm': 'NewPass@123',
            }
        }

    def _profile_dob(self, user):
        """Return the date of birth recorded for the user's account type."""
        student = getattr(user, 'student_profile', None)
        if student is not None:
            return student.date_of_birth
        employee = getattr(user, 'employee_profile', None)
        if employee is not None:
            return employee.date_of_birth
        # Imported alumni have an AlumniProfile but no registration request.
        # Their DOB is stored on the profile at import time.
        alumni_profile = getattr(user, 'alumni_profile', None)
        if alumni_profile is not None and alumni_profile.date_of_birth:
            return alumni_profile.date_of_birth
        from alumni.models import AlumniRegistrationRequest
        registration = AlumniRegistrationRequest.objects.filter(
            applicant_user=user,
        ).only('date_of_birth').first()
        if registration is not None:
            return registration.date_of_birth
        return None

    def _matches_legacy_alumni_dob(self, user, date_of_birth):
        """Support old alumni requests whose DOB predates the stored DOB field."""
        if getattr(getattr(user, 'role', None), 'name', None) != 'alumni':
            return False

        from alumni.models import AlumniRegistrationRequest
        registration = AlumniRegistrationRequest.objects.filter(
            applicant_user=user,
            status='approved',
        ).only('date_of_birth').first()
        if registration is None or registration.date_of_birth is not None:
            return False

        return user.check_password(date_of_birth.strftime('%d%m%Y')) or user.check_password(
            date_of_birth.isoformat(),
        )

    def validate_new_password(self, value):
        if len(value) < 8:
            raise serializers.ValidationError("Password must be at least 8 characters long.")
        if not any(char.isalpha() for char in value):
            raise serializers.ValidationError("Password must contain at least one letter.")
        if not any(char.isdigit() for char in value):
            raise serializers.ValidationError("Password must contain at least one number.")
        return value

    def validate(self, attrs):
        if attrs['new_password'] != attrs['new_password_confirm']:
            raise serializers.ValidationError({"new_password_confirm": "Password fields didn't match."})

        # Identity lookup must run across ALL institutions (anonymous request;
        # the institution middleware scopes queries to one institution)
        from institution.models import set_allow_all
        set_allow_all(True)

        candidates = list(
            CustomUser.objects.filter(is_active=True, email__iexact=attrs['email'])
        )

        # The DOB must single out exactly one account - several accounts can
        # legitimately share one email (e.g. siblings with a parent's email)
        date_of_birth = attrs['date_of_birth']
        matches = [
            user for user in candidates
            if self._profile_dob(user) == date_of_birth
            or self._matches_legacy_alumni_dob(user, date_of_birth)
        ]

        if len(matches) != 1:
            raise serializers.ValidationError({"detail": self.GENERIC_ERROR})

        user = matches[0]
        try:
            validate_password(attrs['new_password'], user=user)
        except ValidationError as exc:
            messages = exc.messages if hasattr(exc, 'messages') else [str(exc)]
            raise serializers.ValidationError({"new_password": messages})

        attrs['user'] = user
        return attrs

    def save(self, **kwargs):
        user = self.validated_data['user']
        user.set_password(self.validated_data['new_password'])
        user.save(update_fields=['password'])
        return user


class FacultyHODCreateSerializer(serializers.ModelSerializer):
    """
    Serializer for Principals to create Faculty and HOD user accounts.
    Includes password field and restricts role creation to faculty/hod only.
    """
    password = serializers.CharField(write_only=True, required=True, style={'input_type': 'password'})
    password_confirm = serializers.CharField(write_only=True, required=True, style={'input_type': 'password'})
    role_id = serializers.IntegerField(write_only=True)

    class Meta(metaclass=LiveExampleMeta):
        model = CustomUser
        fields = [
            'email', 'username', 'first_name', 'last_name', 'role_id',
            'phone', 'password', 'password_confirm'
        ]
        swagger_schema_fields = {
            'example': {
                'email': 'suresh.bhat@puc.edu',
                'username': 'suresh.bhat',
                'first_name': 'Suresh',
                'last_name': 'Bhat',
                'role_id': 4,
                'phone': '+919812345678',
                'password': 'ChangeMe@123',
                'password_confirm': 'ChangeMe@123',
            }
        }

    def validate_password(self, value):
        if len(value) < 8:
            raise serializers.ValidationError("Password must be at least 8 characters long.")
        if not any(char.isalpha() for char in value):
            raise serializers.ValidationError("Password must contain at least one letter.")
        if not any(char.isdigit() for char in value):
            raise serializers.ValidationError("Password must contain at least one number.")
        validate_password(value)
        return value

    def validate(self, attrs):
        if attrs['password'] != attrs['password_confirm']:
            raise serializers.ValidationError({"password_confirm": "Password fields didn't match."})
        return attrs

    def validate_role_id(self, value):
        """
        Validate that the role is a staff role (not super_admin, hr_manager, principal, or student).
        Staff roles can create other staff accounts.
        """
        try:
            role = Role.objects.get(id=value)
            # Exclude high-level roles and student role
            if role.name in ['super_admin', 'hr_manager', 'principal', 'student']:
                raise serializers.ValidationError(
                    f"Cannot create {role.display_name or role.name} accounts through this form."
                )
        except Role.DoesNotExist:
            raise serializers.ValidationError("Invalid role ID.")
        return value

    def create(self, validated_data):
        validated_data.pop('password_confirm')
        role_id = validated_data.pop('role_id')
        role = Role.objects.get(id=role_id)

        user = CustomUser.objects.create_user(
            email=validated_data['email'],
            username=validated_data['username'],
            first_name=validated_data['first_name'],
            last_name=validated_data['last_name'],
            role=role,
            password=validated_data['password'],
            phone=validated_data.get('phone', '')
        )
        return user


class HRUserCreateSerializer(serializers.ModelSerializer):
    """
    Serializer for HR Managers to create Faculty, Admin Staff, and Accountant user accounts.
    Includes password field and restricts role creation to faculty/admin_staff/accountant.
    """
    password = serializers.CharField(write_only=True, required=True, style={'input_type': 'password'})
    password_confirm = serializers.CharField(write_only=True, required=True, style={'input_type': 'password'})
    role_id = serializers.IntegerField(write_only=True)

    class Meta(metaclass=LiveExampleMeta):
        model = CustomUser
        fields = [
            'email', 'username', 'first_name', 'last_name', 'role_id',
            'phone', 'password', 'password_confirm'
        ]
        swagger_schema_fields = {
            'example': {
                'email': 'suresh.bhat@puc.edu',
                'username': 'suresh.bhat',
                'first_name': 'Suresh',
                'last_name': 'Bhat',
                'role_id': 4,
                'phone': '+919812345678',
                'password': 'ChangeMe@123',
                'password_confirm': 'ChangeMe@123',
            }
        }

    def validate_password(self, value):
        if len(value) < 8:
            raise serializers.ValidationError("Password must be at least 8 characters long.")
        if not any(char.isalpha() for char in value):
            raise serializers.ValidationError("Password must contain at least one letter.")
        if not any(char.isdigit() for char in value):
            raise serializers.ValidationError("Password must contain at least one number.")
        validate_password(value)
        return value

    def validate(self, attrs):
        if attrs['password'] != attrs['password_confirm']:
            raise serializers.ValidationError({"password_confirm": "Password fields didn't match."})
        return attrs

    def validate_role_id(self, value):
        """
        Validate that the role is a staff role (not super_admin, hr_manager, principal, or student).
        HR Managers can create staff accounts but not high-level admin roles.
        """
        try:
            role = Role.objects.get(id=value)
            # Exclude high-level roles and student role
            if role.name in ['super_admin', 'hr_manager', 'principal', 'student']:
                raise serializers.ValidationError(
                    f"Cannot create {role.display_name or role.name} accounts through this form."
                )
        except Role.DoesNotExist:
            raise serializers.ValidationError("Invalid role ID.")
        return value

    def create(self, validated_data):
        validated_data.pop('password_confirm')
        role_id = validated_data.pop('role_id')
        role = Role.objects.get(id=role_id)

        user = CustomUser.objects.create_user(
            email=validated_data['email'],
            username=validated_data['username'],
            first_name=validated_data['first_name'],
            last_name=validated_data['last_name'],
            role=role,
            password=validated_data['password'],
            phone=validated_data.get('phone', '')
        )
        return user


class LoginSerializer(serializers.Serializer):
    # Accepts either the username or the email address. When several accounts
    # share one email (e.g. siblings with a parent's email), the username must
    # be used instead - the error below says exactly that.
    email = serializers.CharField(required=True, error_messages={"required": "Email or username is required."})
    password = serializers.CharField(required=True, error_messages={"required": "Password is required."}, style={'input_type': 'password'})

    class Meta:
        swagger_schema_fields = {
            'example': {
                'email': 'admin@puc.edu',
                'password': 'ChangeMe@123',
            }
        }

    def validate_email(self, value):
        """Trim whitespace from the login identifier"""
        return value.strip() if value else value

    @staticmethod
    def _alumni_password_candidates(password):
        """Return DOB password spellings accepted for alumni accounts.

        Each item is ``(candidate_to_check, canonical_password)``. The
        canonical password is DDMMYYYY and is used to rehash a separated or
        legacy ISO date once it matches the stored hash.
        """
        candidates = [(password, None)]
        seen = {password}
        raw = password.strip()
        values = [raw]
        normalized = re.sub(r'[-/.\s]', '', raw)
        if normalized and normalized not in values:
            values.append(normalized)

        def add(value, canonical=None):
            if value and value not in seen:
                seen.add(value)
                candidates.append((value, canonical))

        if raw != password:
            add(raw)

        for value in values:
            parsed = None
            if value.isdigit() and len(value) == 8:
                for fmt in ('%d%m%Y', '%Y%m%d'):
                    try:
                        parsed = datetime.strptime(value, fmt).date()
                        break
                    except ValueError:
                        continue
            else:
                for fmt in (
                    '%Y-%m-%d', '%d-%m-%Y', '%d/%m/%Y',
                    '%d.%m.%Y', '%Y/%m/%d',
                ):
                    try:
                        parsed = datetime.strptime(value, fmt).date()
                        break
                    except ValueError:
                        continue

            if parsed is None:
                continue
            canonical = parsed.strftime('%d%m%Y')
            add(canonical, canonical)
            add(parsed.isoformat(), canonical)

        return candidates

    def validate(self, attrs):
        identifier = attrs.get('email')
        password = attrs.get('password')

        if identifier and password:
            from accounts.models import CustomUser

            user = None
            # 1) Exact username match wins
            try:
                user = CustomUser.objects.get(username__iexact=identifier)
            except CustomUser.DoesNotExist:
                # 2) Fall back to email when it maps to exactly one account
                matches = list(CustomUser.objects.filter(email__iexact=identifier)[:2])
                if len(matches) == 1:
                    user = matches[0]
                elif len(matches) > 1:
                    raise serializers.ValidationError({
                        "detail": "Multiple accounts use this email. Please log in with your username instead."
                    })

            if user is None:
                raise serializers.ValidationError({"detail": "Invalid email or password."})

            password_matches = user.check_password(password)
            legacy_alumni_password = False
            replacement_password = None
            is_alumni = (
                getattr(getattr(user, 'role', None), 'name', None) == 'alumni'
            )
            if not password_matches and is_alumni:
                for candidate, canonical in self._alumni_password_candidates(password):
                    if candidate == password or not user.check_password(candidate):
                        continue
                    password_matches = True
                    legacy_alumni_password = True
                    replacement_password = canonical or candidate
                    break

            if not password_matches:
                raise serializers.ValidationError({"detail": "Invalid email or password."})

            if not user.is_active:
                raise serializers.ValidationError({"detail": "Your account has been disabled. Please contact the administrator."})

            if legacy_alumni_password:
                user.set_password(replacement_password or password)
                user.save(update_fields=['password'])

            attrs['user'] = user
        else:
            raise serializers.ValidationError({"detail": "Must include email and password."})

        return attrs


class TokenRefreshSafeSerializer(TokenRefreshSerializer):
    """Refresh serializer that treats a token issued for a since-deleted user
    as an authentication failure (401) instead of an unhandled 500.

    Stock simple-jwt looks the token's user up with the model's default
    manager; when that row is gone (user deleted after the client stored the
    token) CustomUser.DoesNotExist escapes and the endpoint 500s, leaving
    clients stuck with an unusable session instead of sending them to the
    login screen.
    """

    def validate(self, attrs):
        try:
            return super().validate(attrs)
        except CustomUser.DoesNotExist:
            raise AuthenticationFailed("User not found", code="user_not_found")
