# Profile-Managed Type Composition

Zplus profiles define the type composition of a site. The profile is the authoritative place to decide which document types belong to a particular kind of site, while the site's `zplus.toml` is the materialized project configuration.

The intended workflow is:

```text
Type Library
     │
     ▼
  Profile
     │
     ▼
zplus apply
     │
     ├──► site/zplus.toml
     │
     └──► generated navigation
```

This separates **type definition**, **profile composition**, and **site configuration**.

---

## 1. Type Library

Zplus maintains a user-level library of reusable document types.

A type defines things such as:

* name
* label
* folder
* templating behavior
* other type-specific configuration

For example:

```toml
name = "ai"
label = "AI"
folder = "ai"
templated = false
```

The type library answers:

> **What types exist?**

It does not determine which sites use those types.

---

## 2. Profiles

A profile is a composition of types intended for a particular kind of site.

For example:

```toml
name = "niagara-assembly"

types = [
    "mission-control",
    "constellation",
    "role",
    "objective",
    "services",
    "memberships",
    "procedure",
    "policy",
    "ai"
]
```

The profile answers:

> **Which types belong to this kind of site?**

The profile therefore becomes the authoritative source for the site's standard type set.

---

## 3. Adding a Type to a Profile

Types can now be added to profiles from the command line:

```bash
zplus profile-add-type niagara-assembly ai
```

This modifies the user's profile rather than requiring every site using that profile to be edited manually.

The command validates both sides:

* the profile must exist
* the type must exist in the type library
* an existing membership is harmless and idempotent

For example:

```text
$ zplus profile-add-type niagara-assembly ai
✔ added 'ai' to profile 'niagara-assembly'
```

Running it again produces:

```text
'ai' is already in profile 'niagara-assembly'
```

This makes profile composition an explicit operation rather than a manual configuration task.

---

## 4. Applying the Profile to a Site

A site records the profile it belongs to:

```toml
[project]
profile = "niagara-assembly"
```

When running:

```bash
cd ~/Projects/na/sites/company-launch-site
zplus apply
```

Zplus reads the recorded profile and synchronizes the site's manifest with it.

The resulting site manifest contains the profile's types:

```toml
[[type]]
name = "ai"
label = "AI"
folder = "ai"
templated = false
```

The important distinction is that the site does **not** need to know independently that `ai` belongs to `niagara-assembly`.

That relationship is defined by the profile.

---

## 5. Profile Identity Is Recorded by the Site

Existing projects use their recorded profile identity.

Given:

```toml
[project]
profile = "niagara-assembly"
```

running:

```bash
zplus apply
```

continues to use `niagara-assembly`.

Zplus does **not** infer the profile from the site's directory name.

This matters because a site's filesystem name and its conceptual site/profile type do not necessarily have to match.

An explicit profile can be selected with:

```bash
zplus apply --profile another-profile
```

When explicitly supplied, that profile becomes the project's recorded profile.

The resulting model is:

```text
site directory
      │
      └── zplus.toml
             │
             └── [project].profile
                       │
                       ▼
                  Zplus profile
```

rather than:

```text
site directory name
          │
          ▼
       profile
```

---

## 6. Profile Types Are Authoritative

When a profile is applied, its type definitions are synchronized from the current type library.

This means changes flow downward:

```text
type library
     │
     ▼
profile
     │
     ▼
site manifest
```

If the definition of a profile-managed type changes in the type library, `zplus apply` refreshes the corresponding definition in the site.

Profile-managed types therefore do not become independent copies that silently diverge from the type library.

---

## 7. Site-Local Types

The profile does not have to contain every type that a site uses.

A site can contain additional project-local types.

The distinction is:

| Type                 | Source of authority    |
| -------------------- | ---------------------- |
| Profile-managed type | Profile + type library |
| Site-local type      | Site's `zplus.toml`    |

When the profile is synchronized:

1. profile-managed types are refreshed from the type library
2. profile-managed types are placed in profile order
3. existing site-local types are preserved

This allows a site to inherit a common vocabulary without preventing project-specific extensions.

---

## 8. Navigation

Applying a profile also regenerates the site's managed navigation.

The navigation is generated from the resulting manifest and the materialized documentation structure.

For a type such as:

```toml
[[type]]
name = "ai"
label = "AI"
folder = "ai"
```

the corresponding landing page is:

```text
docs/ai/index.md
```

If that landing page exists, the generated navigation can contain:

```toml
{ "AI" = ["ai/index.md"] },
```

### Empty sections

Navigation currently follows the existence of the type's landing page, not the existence of individual content entries.

Therefore a type can appear in the sidebar even when it has zero actual entries if `zplus apply` has materialized its landing page.

The distinction is:

```text
Profile contains type
        │
        ▼
Site manifest contains type
        │
        ▼
Landing page exists
        │
        ▼
Type appears in navigation
```

An actual entry beneath the section is not required by the current navigation generator.

This means the sidebar currently represents **materialized site sections**, rather than strictly sections containing at least one content item.

---

## 9. Example

Suppose `niagara-assembly` initially contains:

```text
mission-control
constellation
role
objective
services
memberships
procedure
policy
...
```

A new type is created in the type library:

```text
ai
```

It is then added to the profile:

```bash
zplus profile-add-type niagara-assembly ai
```

The profile becomes:

```text
niagara-assembly
├── mission-control
├── constellation
├── role
├── objective
├── services
├── memberships
├── procedure
├── policy
└── ai
```

Now any existing site using that profile can synchronize:

```bash
cd ~/Projects/na/sites/company-launch-site
zplus apply
```

The resulting flow is:

```text
~/.config/zplus/types/
        │
        │  ai
        ▼
~/.config/zplus/profiles/
        │
        │  niagara-assembly
        │  + ai
        ▼
site/zplus.toml
        │
        │  [[type]] ai
        ▼
docs/ai/index.md
        │
        ▼
generated navigation
```

The site has acquired the new type without manually editing its `zplus.toml`.

---

## 10. Design Principle

The central principle is:

> **Define types once, compose them into profiles, and materialize profiles into sites.**

This creates a clear hierarchy:

```text
             Type Library
                  │
                  ▼
              Profiles
                  │
                  ▼
                Sites
                  │
                  ▼
        Materialized Documents
                  │
                  ▼
             Navigation
```

The type library defines the vocabulary.

The profile defines the composition.

The site records which profile it uses and materializes that composition.

`zplus apply` is the synchronization boundary between those layers.

This avoids maintaining the same type configuration independently across every site while still allowing individual projects to extend their inherited configuration.
