# Third-party notices

Each Flow Tool Kit plugin ships one design system in its `design-system/` folder: FlowToolKit Forms in Flow Tool Kit,
FlowToolKit Site Blocks in Flow Tool Kit (Sites) (with its own copies of the Forms libraries and photos). Both plugins
carry this same notice. The design systems are built for previews: they render designs the way the Flow Tool Kit package
renders forms and site blocks in a Salesforce org. They hold the code and art below. Everything else in them is Flow
Tool Kit's own, under the plugin's `LICENSE`.

| What | Where | Licence |
| :- | :- | :- |
| React 18.3.1 and ReactDOM 18.3.1 (with the scheduler and a Modernizr excerpt inside ReactDOM) | `design-system/components/lib/react*.production.min.js` | MIT |
| Lightning Web Components engine and synthetic shadow (Salesforce) | compiled into the Site Blocks `design-system/components/bundle.js` (Flow Tool Kit (Sites)) | MIT |
| Polymer Project code inside the LWC synthetic shadow | compiled into the Site Blocks `design-system/components/bundle.js` (Flow Tool Kit (Sites)) | BSD-3-Clause (Polymer) |
| tslib helpers (Microsoft) | compiled into the Site Blocks `design-system/components/bundle.js` (Flow Tool Kit (Sites)) | 0BSD |
| Salesforce Lightning Design System (SLDS) stylesheets: the LWR sheet carries the npm build 2.264.3 (`@salesforce-ux/design-system`); the Aura sheet carries SLDS as Aura sites serve it (Salesforce's Aura build of SLDS, captured 2026-11-05, its rules unmodified) | inside the Site Blocks `bundle.css` and `bundle-lwr.css` | BSD-3-Clause |
| SLDS icons 2.30.7 and SLDS illustrations, unmodified artwork | `design-system/components/lib/slds-icons-2.30.7.js` and `ftk-illustrations.js` | CC BY-ND 4.0 |
| The DM Sans font 4.004 (variable, weights 100 to 1000), the file unmodified | the font file in `design-system/fonts/`; the review canvases still link Google Fonts | SIL Open Font License 1.1 |
| The packaged photos, mascots, volunteer art and FlowToolKit logos | `design-system/assets/` | Flow Tool Kit's own, licensed for use with Flow Tool Kit |

## No Salesforce runtime CSS

The Site Blocks stylesheets carry SLDS and Flow Tool Kit's own CSS only. The Experience Cloud runtime CSS (an Aura site's theme
tokens, Flexible Layout and Customer Service theme styles; an LWR site's `--dxp` hook sheets, SLDS extensions and platform
component styles) is not included: Flow Tool Kit's own CSS draws the layout, header, footer and platform components the
previews show.

## The licences

### MIT: React and ReactDOM

Copyright (c) Facebook, Inc. and its affiliates. Modernizr: Copyright (c) Faruk Ates, Paul Irish, Alex Sexton and the Modernizr contributors.

```text
Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated
documentation files (the "Software"), to deal in the Software without restriction, including without limitation the
rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit
persons to whom the Software is furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all copies or substantial portions of the
Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE
WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR
COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR
OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
```

### MIT: Lightning Web Components

Copyright (c) 2018 to 2026, Salesforce, Inc. All rights reserved.

```text
Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated
documentation files (the "Software"), to deal in the Software without restriction, including without limitation the
rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit
persons to whom the Software is furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all copies or substantial portions of the
Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE
WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR
COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR
OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
```

### BSD-3-Clause: the Polymer Project

Copyright (c) 2014 The Polymer Authors. All rights reserved. (polymer.github.io/LICENSE.txt)

```text
Redistribution and use in source and binary forms, with or without modification, are permitted provided that the
following conditions are met:

1. Redistributions of source code must retain the above copyright notice, this list of conditions and the following
   disclaimer.
2. Redistributions in binary form must reproduce the above copyright notice, this list of conditions and the following
   disclaimer in the documentation and/or other materials provided with the distribution.
3. Neither the name of Google Inc. nor the names of its contributors may be used to endorse or promote products derived
   from this software without specific prior written permission.

THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS" AND ANY EXPRESS OR IMPLIED WARRANTIES,
INCLUDING, BUT NOT LIMITED TO, THE IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE
DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT HOLDER OR CONTRIBUTORS BE LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL,
SPECIAL, EXEMPLARY, OR CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR
SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY OF LIABILITY,
WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE
OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
```

### 0BSD: tslib

Copyright (c) Microsoft Corporation.

```text
Permission to use, copy, modify, and/or distribute this software for any purpose with or without fee is hereby
granted.

THE SOFTWARE IS PROVIDED "AS IS" AND THE AUTHOR DISCLAIMS ALL WARRANTIES WITH REGARD TO THIS SOFTWARE INCLUDING ALL
IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS. IN NO EVENT SHALL THE AUTHOR BE LIABLE FOR ANY SPECIAL, DIRECT,
INDIRECT, OR CONSEQUENTIAL DAMAGES OR ANY DAMAGES WHATSOEVER RESULTING FROM LOSS OF USE, DATA OR PROFITS, WHETHER IN AN
ACTION OF CONTRACT, NEGLIGENCE OR OTHER TORTIOUS ACTION, ARISING OUT OF OR IN CONNECTION WITH THE USE OR PERFORMANCE
OF THIS SOFTWARE.
```

### BSD-3-Clause: Salesforce Lightning Design System stylesheets

Copyright (c) 2015 to present, Salesforce, Inc. All rights reserved.

```text
Redistribution and use in source and binary forms, with or without modification, are permitted provided that the
following conditions are met:

1. Redistributions of source code must retain the above copyright notice, this list of conditions and the following
   disclaimer.
2. Redistributions in binary form must reproduce the above copyright notice, this list of conditions and the following
   disclaimer in the documentation and/or other materials provided with the distribution.
3. Neither the name of Salesforce, Inc. nor the names of its contributors may be used to endorse or promote products derived
   from this software without specific prior written permission.

THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS" AND ANY EXPRESS OR IMPLIED WARRANTIES,
INCLUDING, BUT NOT LIMITED TO, THE IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE
DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT HOLDER OR CONTRIBUTORS BE LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL,
SPECIAL, EXEMPLARY, OR CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR
SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY OF LIABILITY,
WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE
OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
```

### CC BY-ND 4.0: SLDS icons and illustrations

Copyright Salesforce, Inc. The artwork is unchanged: each icon takes its base color from the surrounding text, as `lightning-icon` draws it. The same text ships beside the icons as `design-system/assets/Icons/License-for-icons.txt`.

```text
Creative Commons Attribution-NoDerivatives 4.0 International Public License
https://creativecommons.org/licenses/by-nd/4.0/legalcode



SUMMARY OF THE LICENSE:

You are free to:

* Share — copy and redistribute the material in any medium or format
  for any purpose, even commercially.
* The licensor cannot revoke these freedoms as long as you follow the
  license terms.

Under the following terms:

* Attribution — You must give appropriate credit, provide a link to
  the license, and indicate if changes were made. You may do so in any
  reasonable manner, but not in any way that suggests the licensor
  endorses you or your use.
* NoDerivatives — If you remix, transform, or build upon the material,
  you may not distribute the modified material.

No additional restrictions — You may not apply legal terms or
technological measures that legally restrict others from doing
anything the license permits.



FULL LICENSE TEXT:

By exercising the Licensed Rights (defined below), You accept and
agree to be bound by the terms and conditions of this Creative Commons
Attribution-NoDerivatives 4.0 International Public License ("Public
License"). To the extent this Public License may be interpreted as a
contract, You are granted the Licensed Rights in consideration of Your
acceptance of these terms and conditions, and the Licensor grants You
such rights in consideration of benefits the Licensor receives from
making the Licensed Material available under these terms and
conditions.

Section 1 – Definitions.
a. Adapted Material means material subject to Copyright and Similar
   Rights that is derived from or based upon the Licensed Material and
   in which the Licensed Material is translated, altered, arranged,
   transformed, or otherwise modified in a manner requiring permission
   under the Copyright and Similar Rights held by the Licensor. For
   purposes of this Public License, where the Licensed Material is a
   musical work, performance, or sound recording, Adapted Material is
   always produced where the Licensed Material is synched in timed
   relation with a moving image.
b. Copyright and Similar Rights means copyright and/or similar rights
   closely related to copyright including, without limitation,
   performance, broadcast, sound recording, and Sui Generis Database
   Rights, without regard to how the rights are labeled or
   categorized. For purposes of this Public License, the rights
   specified in Section 2(b)(1)-(2) (#s2b) are not Copyright and
   Similar Rights.
c. Effective Technological Measures means those measures that, in the
   absence of proper authority, may not be circumvented under laws
   fulfilling obligations under Article 11 of the WIPO Copyright
   Treaty adopted on December 20, 1996, and/or similar international
   agreements.
d. Exceptions and Limitations means fair use, fair dealing, and/or any
   other exception or limitation to Copyright and Similar Rights that
   applies to Your use of the Licensed Material.
e. Licensed Material means the artistic or literary work, database, or
   other material to which the Licensor applied this Public License.
f. Licensed Rights means the rights granted to You subject to the
   terms and conditions of this Public License, which are limited to
   all Copyright and Similar Rights that apply to Your use of the
   Licensed Material and that the Licensor has authority to license.
g. Licensor means the individual(s) or entity(ies) granting rights
   under this Public License.
h. Share means to provide material to the public by any means or
   process that requires permission under the Licensed Rights, such as
   reproduction, public display, public performance, distribution,
   dissemination, communication, or importation, and to make material
   available to the public including in ways that members of the
   public may access the material from a place and at a time
   individually chosen by them.
i. Sui Generis Database Rights means rights other than copyright
   resulting from Directive 96/9/EC of the European Parliament and of
   the Council of 11 March 1996 on the legal protection of databases,
   as amended and/or succeeded, as well as other essentially
   equivalent rights anywhere in the world.
j. You means the individual or entity exercising the Licensed Rights
   under this Public License. Your has a corresponding meaning.

Section 2 – Scope.
a. License grant.
  1. Subject to the terms and conditions of this Public License, the
     Licensor hereby grants You a worldwide, royalty-free, non-
     sublicensable, non-exclusive, irrevocable license to exercise the
     Licensed Rights in the Licensed Material to:
    A. reproduce and Share the Licensed Material, in whole or in part;
       and
    B. produce and reproduce, but not Share, Adapted Material.
  2. Exceptions and Limitations. For the avoidance of doubt, where
     Exceptions and Limitations apply to Your use, this Public License
     does not apply, and You do not need to comply with its terms and
     conditions.
  3. Term. The term of this Public License is specified in Section
     6(a) (#s6a) .
  4. Media and formats; technical modifications allowed. The Licensor
     authorizes You to exercise the Licensed Rights in all media and
     formats whether now known or hereafter created, and to make
     technical modifications necessary to do so. The Licensor waives
     and/or agrees not to assert any right or authority to forbid You
     from making technical modifications necessary to exercise the
     Licensed Rights, including technical modifications necessary to
     circumvent Effective Technological Measures. For purposes of this
     Public License, simply making modifications authorized by this
     Section 2(a)(4) (#s2a4) never produces Adapted Material.
  5. Downstream recipients.
    A. Offer from the Licensor – Licensed Material. Every recipient of
       the Licensed Material automatically receives an offer from the
       Licensor to exercise the Licensed Rights under the terms and
       conditions of this Public License.
    B. No downstream restrictions. You may not offer or impose any
       additional or different terms or conditions on, or apply any
       Effective Technological Measures to, the Licensed Material if
       doing so restricts exercise of the Licensed Rights by any
       recipient of the Licensed Material.
  6. No endorsement. Nothing in this Public License constitutes or may
     be construed as permission to assert or imply that You are, or
     that Your use of the Licensed Material is, connected with, or
     sponsored, endorsed, or granted official status by, the Licensor
     or others designated to receive attribution as provided in
     Section 3(a)(1)(A)(i) (#s3a1Ai) .
b. Other rights.
  1. Moral rights, such as the right of integrity, are not licensed
     under this Public License, nor are publicity, privacy, and/or
     other similar personality rights; however, to the extent
     possible, the Licensor waives and/or agrees not to assert any
     such rights held by the Licensor to the limited extent necessary
     to allow You to exercise the Licensed Rights, but not otherwise.
  2. Patent and trademark rights are not licensed under this Public
     License.
  3. To the extent possible, the Licensor waives any right to collect
     royalties from You for the exercise of the Licensed Rights,
     whether directly or through a collecting society under any
     voluntary or waivable statutory or compulsory licensing scheme.
     In all other cases the Licensor expressly reserves any right to
     collect such royalties.

Section 3 – License Conditions.
Your exercise of the Licensed Rights is expressly made subject to the
following conditions.
a. Attribution.
  1. If You Share the Licensed Material, You must:
    A. retain the following if it is supplied by the Licensor with the
       Licensed Material:
      i. identification of the creator(s) of the Licensed Material and
         any others designated to receive attribution, in any
         reasonable manner requested by the Licensor (including by
         pseudonym if designated); ii. a copyright notice; iii. a
         notice that refers to this Public License; iv. a notice that
         refers to the disclaimer of warranties;
      v. a URI or hyperlink to the Licensed Material to the extent
         reasonably practicable;
    B. indicate if You modified the Licensed Material and retain an
       indication of any previous modifications; and
    C. indicate the Licensed Material is licensed under this Public
       License, and include the text of, or the URI or hyperlink to,
       this Public License. For the avoidance of doubt, You do not
       have permission under this Public License to Share Adapted
       Material.
  2. You may satisfy the conditions in Section 3(a)(1) (#s3a1) in any
     reasonable manner based on the medium, means, and context in
     which You Share the Licensed Material. For example, it may be
     reasonable to satisfy the conditions by providing a URI or
     hyperlink to a resource that includes the required information.
  3. If requested by the Licensor, You must remove any of the
     information required by Section 3(a)(1)(A) (#s3a1A) to the extent
     reasonably practicable.

Section 4 – Sui Generis Database Rights.
Where the Licensed Rights include Sui Generis Database Rights that
apply to Your use of the Licensed Material:
  a. for the avoidance of doubt, Section 2(a)(1) (#s2a1) grants You
     the right to extract, reuse, reproduce, and Share all or a
     substantial portion of the contents of the database, provided You
     do not Share Adapted Material;
  b. if You include all or a substantial portion of the database
     contents in a database in which You have Sui Generis Database
     Rights, then the database in which You have Sui Generis Database
     Rights (but not its individual contents) is Adapted Material; and
  c. You must comply with the conditions in Section 3(a) (#s3a) if You
     Share all or a substantial portion of the contents of the
     database.

For the avoidance of doubt, this Section 4 (#s4) supplements and does
not replace Your obligations under this Public License where the
Licensed Rights include other Copyright and Similar Rights.

Section 5 – Disclaimer of Warranties and Limitation of Liability.
a. Unless otherwise separately undertaken by the Licensor, to the
   extent possible, the Licensor offers the Licensed Material as-is
   and as-available, and makes no representations or warranties of any
   kind concerning the Licensed Material, whether express, implied,
   statutory, or other. This includes, without limitation, warranties
   of title, merchantability, fitness for a particular purpose, non-
   infringement, absence of latent or other defects, accuracy, or the
   presence or absence of errors, whether or not known or
   discoverable. Where disclaimers of warranties are not allowed in
   full or in part, this disclaimer may not apply to You.
b. To the extent possible, in no event will the Licensor be liable to
   You on any legal theory (including, without limitation, negligence)
   or otherwise for any direct, special, indirect, incidental,
   consequential, punitive, exemplary, or other losses, costs,
   expenses, or damages arising out of this Public License or use of
   the Licensed Material, even if the Licensor has been advised of the
   possibility of such losses, costs, expenses, or damages. Where a
   limitation of liability is not allowed in full or in part, this
   limitation may not apply to You.

c. The disclaimer of warranties and limitation of liability provided
   above shall be interpreted in a manner that, to the extent
   possible, most closely approximates an absolute disclaimer and
   waiver of all liability.

Section 6 – Term and Termination.
a. This Public License applies for the term of the Copyright and
   Similar Rights licensed here. However, if You fail to comply with
   this Public License, then Your rights under this Public License
   terminate automatically.
b. Where Your right to use the Licensed Material has terminated under
   Section 6(a) (#s6a) , it reinstates:
  1. automatically as of the date the violation is cured, provided it
     is cured within 30 days of Your discovery of the violation; or
  2. upon express reinstatement by the Licensor. For the avoidance of
     doubt, this Section 6(b) (#s6b) does not affect any right the
     Licensor may have to seek remedies for Your violations of this
     Public License.
c. For the avoidance of doubt, the Licensor may also offer the
   Licensed Material under separate terms or conditions or stop
   distributing the Licensed Material at any time; however, doing so
   will not terminate this Public License.
d. Sections 1 (#s1) , 5 (#s5) , 6 (#s6) , 7 (#s7) , and 8 (#s8)
   survive termination of this Public License.

Section 7 – Other Terms and Conditions.
a. The Licensor shall not be bound by any additional or different
   terms or conditions communicated by You unless expressly agreed.
b. Any arrangements, understandings, or agreements regarding the
   Licensed Material not stated herein are separate from and
   independent of the terms and conditions of this Public License.

Section 8 – Interpretation.
a. For the avoidance of doubt, this Public License does not, and shall
   not be interpreted to, reduce, limit, restrict, or impose
   conditions on any use of the Licensed Material that could lawfully
   be made without permission under this Public License.
b. To the extent possible, if any provision of this Public License is
   deemed unenforceable, it shall be automatically reformed to the
   minimum extent necessary to make it enforceable. If the provision
   cannot be reformed, it shall be severed from this Public License
   without affecting the enforceability of the remaining terms and
   conditions.
c. No term or condition of this Public License will be waived and no
   failure to comply consented to unless expressly agreed to by the
   Licensor.
d. Nothing in this Public License constitutes or may be interpreted as
   a limitation upon, or waiver of, any privileges and immunities that
   apply to the Licensor or You, including from the legal processes of
   any jurisdiction or authority.
```

### SIL Open Font License 1.1: DM Sans

The font file is the one Google Fonts publishes, unchanged, under another file name. The same text ships beside it in `design-system/fonts/`.

```text
Copyright 2014 The DM Sans Project Authors (https://github.com/googlefonts/dm-fonts)

This Font Software is licensed under the SIL Open Font License, Version 1.1.
This license is copied below, and is also available with a FAQ at:
https://scripts.sil.org/OFL


-----------------------------------------------------------
SIL OPEN FONT LICENSE Version 1.1 - 26 February 2007
-----------------------------------------------------------

PREAMBLE
The goals of the Open Font License (OFL) are to stimulate worldwide
development of collaborative font projects, to support the font creation
efforts of academic and linguistic communities, and to provide a free and
open framework in which fonts may be shared and improved in partnership
with others.

The OFL allows the licensed fonts to be used, studied, modified and
redistributed freely as long as they are not sold by themselves. The
fonts, including any derivative works, can be bundled, embedded, 
redistributed and/or sold with any software provided that any reserved
names are not used by derivative works. The fonts and derivatives,
however, cannot be released under any other type of license. The
requirement for fonts to remain under this license does not apply
to any document created using the fonts or their derivatives.

DEFINITIONS
"Font Software" refers to the set of files released by the Copyright
Holder(s) under this license and clearly marked as such. This may
include source files, build scripts and documentation.

"Reserved Font Name" refers to any names specified as such after the
copyright statement(s).

"Original Version" refers to the collection of Font Software components as
distributed by the Copyright Holder(s).

"Modified Version" refers to any derivative made by adding to, deleting,
or substituting -- in part or in whole -- any of the components of the
Original Version, by changing formats or by porting the Font Software to a
new environment.

"Author" refers to any designer, engineer, programmer, technical
writer or other person who contributed to the Font Software.

PERMISSION & CONDITIONS
Permission is hereby granted, free of charge, to any person obtaining
a copy of the Font Software, to use, study, copy, merge, embed, modify,
redistribute, and sell modified and unmodified copies of the Font
Software, subject to the following conditions:

1) Neither the Font Software nor any of its individual components,
in Original or Modified Versions, may be sold by itself.

2) Original or Modified Versions of the Font Software may be bundled,
redistributed and/or sold with any software, provided that each copy
contains the above copyright notice and this license. These can be
included either as stand-alone text files, human-readable headers or
in the appropriate machine-readable metadata fields within text or
binary files as long as those fields can be easily viewed by the user.

3) No Modified Version of the Font Software may use the Reserved Font
Name(s) unless explicit written permission is granted by the corresponding
Copyright Holder. This restriction only applies to the primary font name as
presented to the users.

4) The name(s) of the Copyright Holder(s) or the Author(s) of the Font
Software shall not be used to promote, endorse or advertise any
Modified Version, except to acknowledge the contribution(s) of the
Copyright Holder(s) and the Author(s) or with their explicit written
permission.

5) The Font Software, modified or unmodified, in part or in whole,
must be distributed entirely under this license, and must not be
distributed under any other license. The requirement for fonts to
remain under this license does not apply to any document created
using the Font Software.

TERMINATION
This license becomes null and void if any of the above conditions are
not met.

DISCLAIMER
THE FONT SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND,
EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO ANY WARRANTIES OF
MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT
OF COPYRIGHT, PATENT, TRADEMARK, OR OTHER RIGHT. IN NO EVENT SHALL THE
COPYRIGHT HOLDER BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY,
INCLUDING ANY GENERAL, SPECIAL, INDIRECT, INCIDENTAL, OR CONSEQUENTIAL
DAMAGES, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING
FROM, OUT OF THE USE OR INABILITY TO USE THE FONT SOFTWARE OR FROM
OTHER DEALINGS IN THE FONT SOFTWARE.
```
